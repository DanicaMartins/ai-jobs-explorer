"""
STAGE 4 ONLY — collects the NEXT 5,000 articles after Stage 3 (pages 6–10 of the same list).

Same query, dates, and US National Online News collection as Stage 3.
Uses paginated story_list (page_size=1000). Does NOT use story_sample.

Resume strategy:
  1. If data/raw/mediacloud_stage3_resume_token.txt exists, start there (page 6).
  2. Otherwise advance-skip: 5 API calls walk pages 1–5 without saving rows, then collect.

Tokens are not guaranteed to last forever; if resume fails, delete the token file
and re-run (advance-skip will be used).

Does NOT call story_count, languages, or scrape URLs.
Does NOT overwrite Stage 1–3 CSV files.
"""

from __future__ import annotations

import os
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Configuration — same search as Stage 3
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage4_5000.csv"
META_PATH = REPO_ROOT / "data" / "raw" / "mediacloud_stage4_meta.txt"
STAGE3_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage3_5000.csv"
RESUME_TOKEN_PATH = REPO_ROOT / "data" / "raw" / "mediacloud_stage3_resume_token.txt"

TARGET_SIZE = 5000
PAGE_SIZE = 1000
MAX_COLLECT_PAGES = 5
ADVANCE_PAGES = 5  # skip first 5 pages when no resume token (matches Stage 3 page count)

QUERY = (
    '("artificial intelligence" OR "AI" OR "generative AI" OR "ChatGPT" OR "Claude" OR '
    '"large language model" OR LLM OR automation OR "machine learning") '
    "AND "
    '(jobs OR employment OR workers OR workplace OR workforce OR hiring OR layoffs OR '
    '"job cuts" OR reskilling OR upskilling OR "Accounting" OR "Data & Analytics" OR '
    '"Software Development" OR "Arts & Entertainments" OR '
    '"Marketing Media & Communications" OR "Scientific Research & Development" OR '
    '"job market")'
)

START_DATE = date(2020, 1, 1)
END_DATE = date(2026, 5, 29)
US_NATIONAL_COLLECTION_ID = 34412234

CSV_COLUMNS = [
    "article_id",
    "title",
    "url",
    "publication_date",
    "source_name",
    "source_domain",
    "language",
    "country",
    "media_type",
    "query_used",
]

API_FIELD_MAP = {
    "article_id": "id",
    "title": "title",
    "url": "url",
    "publication_date": "publish_date",
    "source_name": "media_name",
    "source_domain": "media_url",
    "language": "language",
}


def _domain_from_url(url: str | None) -> str | None:
    if not url:
        return None
    try:
        return urlparse(url).netloc or None
    except Exception:
        return None


def _story_dedup_key(story: dict) -> str | None:
    url = story.get("url")
    if url and str(url).strip():
        return f"url:{str(url).strip()}"
    story_id = story.get("id")
    if story_id and str(story_id).strip():
        return f"id:{str(story_id).strip()}"
    return None


def _row_dedup_key_from_csv(url, article_id) -> str | None:
    if url is not None and str(url).strip() and str(url).strip().lower() != "nan":
        return f"url:{str(url).strip()}"
    if article_id is not None and str(article_id).strip() and str(article_id).strip().lower() != "nan":
        return f"id:{str(article_id).strip()}"
    return None


# ---------------------------------------------------------------------------
# Load API key from .env
# ---------------------------------------------------------------------------


def load_api_key() -> str:
    load_dotenv(REPO_ROOT / ".env")
    api_key = os.getenv("MEDIACLOUD_API_KEY", "").strip()
    if not api_key or api_key == "your_key_here":
        print(
            "Error: MEDIACLOUD_API_KEY is missing or still the placeholder in .env\n"
            f"  Expected file: {REPO_ROOT / '.env'}\n"
            "  Add your key from https://search.mediacloud.org/ and run again.",
            file=sys.stderr,
        )
        sys.exit(1)
    return api_key


def load_exclude_keys_from_stage3() -> set[str]:
    """URLs and article_ids already collected in Stage 3 — skip when building Stage 4."""
    keys: set[str] = set()
    if not STAGE3_CSV.is_file():
        print(f"Warning: {STAGE3_CSV.name} not found; cannot pre-filter Stage 3 overlap.\n")
        return keys

    df = pd.read_csv(STAGE3_CSV)
    for _, row in df.iterrows():
        key = _row_dedup_key_from_csv(row.get("url"), row.get("article_id"))
        if key:
            keys.add(key)
    print(f"Loaded {len(keys)} exclude keys from {STAGE3_CSV.name}\n")
    return keys


def read_resume_token() -> str | None:
    if not RESUME_TOKEN_PATH.is_file():
        return None
    token = RESUME_TOKEN_PATH.read_text(encoding="utf-8").strip()
    return token or None


def _story_list_page(search, pagination_token: str | None) -> tuple[list, str | None]:
    return search.story_list(
        QUERY,
        START_DATE,
        END_DATE,
        collection_ids=[US_NATIONAL_COLLECTION_ID],
        page_size=PAGE_SIZE,
        pagination_token=pagination_token,
    )


def advance_pagination(search, start_token: str | None, pages: int) -> tuple[str | None, int]:
    """
    Walk forward through `pages` API pages without keeping stories.
    Returns (token after advance, api_requests used).
    """
    token = start_token
    requests = 0
    for i in range(pages):
        print(f"  Advance {i + 1}/{pages} (skip pages 1–{pages} of result list)...", flush=True)
        try:
            _page, token = _story_list_page(search, token)
        except Exception as exc:
            print(f"  Advance failed: {exc}")
            raise
        requests += 1
        if token is None:
            print("  (no pagination token after advance — index may have fewer than 6 pages)")
            break
    return token, requests


def collect_stories(
    search,
    pagination_token: str | None,
    exclude_keys: set[str],
) -> tuple[list[dict], int, str | None]:
    """Collect up to TARGET_SIZE stories not in exclude_keys."""
    all_stories: list[dict] = []
    seen_keys: set[str] = set(exclude_keys)
    token = pagination_token
    api_requests = 0

    while len(all_stories) < TARGET_SIZE and api_requests < MAX_COLLECT_PAGES:
        page_num = api_requests + 1
        print(f"  Collect {page_num}/{MAX_COLLECT_PAGES}...", flush=True)

        page, token = _story_list_page(search, token)
        api_requests += 1

        if not page:
            print("  (empty page — stopping)")
            break

        added = 0
        skipped = 0
        for story in page:
            if len(all_stories) >= TARGET_SIZE:
                break
            key = _story_dedup_key(story)
            if key is not None and key in seen_keys:
                skipped += 1
                continue
            if key is not None:
                seen_keys.add(key)
            all_stories.append(story)
            added += 1

        print(f"  Received {len(page)} rows, kept {added} new, skipped {skipped} (total {len(all_stories)})")

        if token is None:
            print("  (no pagination token — no more pages)")
            break

    return all_stories[:TARGET_SIZE], api_requests, token


def fetch_stage4(api_key: str) -> tuple[list[dict], int, str]:
    import mediacloud.api
    import mediacloud.error

    search = mediacloud.api.SearchApi(api_key)
    exclude_keys = load_exclude_keys_from_stage3()

    print("Stage 4: next 5,000 articles (story_list pages 6–10 of same query)...")
    print(f"  Dates: {START_DATE} to {END_DATE}")
    print(f"  Collection: US National Online News (id={US_NATIONAL_COLLECTION_ID})")
    print(f"  Target: {TARGET_SIZE} new articles\n")

    api_requests = 0
    strategy = ""

    resume_token = read_resume_token()
    if resume_token:
        print(f"Using resume token from {RESUME_TOKEN_PATH.name}\n")
        strategy = "resume_token"
        pagination_token = resume_token
    else:
        print(
            "No resume token found — advance-skip: 5 requests to reach page 6, "
            "then 5 collect requests.\n"
        )
        strategy = "advance_skip"
        pagination_token = None
        try:
            pagination_token, advance_requests = advance_pagination(
                search, None, ADVANCE_PAGES
            )
            api_requests += advance_requests
        except mediacloud.error.APIResponseError:
            print(
                "\nResume/advance failed. Delete the token file if present and retry, "
                "or check your API key.\n",
                file=sys.stderr,
            )
            raise

    try:
        stories, collect_requests, _final_token = collect_stories(
            search, pagination_token, exclude_keys
        )
    except mediacloud.error.APIResponseError as exc:
        if strategy == "resume_token" and RESUME_TOKEN_PATH.is_file():
            print(
                f"\nToken in {RESUME_TOKEN_PATH.name} may have expired. "
                "Delete it and re-run to use advance-skip instead.\n",
                file=sys.stderr,
            )
        raise exc

    api_requests += collect_requests
    return stories, api_requests, strategy


def story_to_row(story: dict) -> dict:
    row = {col: None for col in CSV_COLUMNS}
    row["query_used"] = QUERY

    for csv_col, api_key in API_FIELD_MAP.items():
        row[csv_col] = story.get(api_key)

    pub = row.get("publication_date")
    if pub is not None and hasattr(pub, "isoformat"):
        row["publication_date"] = pub.isoformat()

    domain = _domain_from_url(story.get("url")) or _domain_from_url(story.get("media_url"))
    if domain:
        row["source_domain"] = domain

    row["country"] = None
    row["media_type"] = None

    return row


def print_stage4_summary(df: pd.DataFrame, api_requests: int, strategy: str) -> None:
    en_count = (df["language"] == "en").sum() if "language" in df.columns else 0
    shortfall = len(df) < TARGET_SIZE

    print("=" * 60)
    print("STAGE 4 COLLECTION SUMMARY")
    print("=" * 60)
    print(f"1. Stage 4 raw rows saved: {len(df)} -> {OUTPUT_CSV}")
    print(f"2. Estimated API requests used: {api_requests}")
    print(f"   Strategy: {strategy}")
    print(f"3. Fewer than 5,000 rows returned: {shortfall}")
    print(f"   (English in sample: {en_count}/{len(df)} with language='en')")
    print("=" * 60)
    print("\nNext step: python scripts/deduplicate_mediacloud.py")


def main() -> None:
    api_key = load_api_key()
    stories, api_requests, strategy = fetch_stage4(api_key)
    print(f"\nCollected {len(stories)} stories for Stage 4.\n")

    df = pd.DataFrame([story_to_row(s) for s in stories], columns=CSV_COLUMNS)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)
    META_PATH.write_text(str(api_requests), encoding="utf-8")
    print(f"Wrote {OUTPUT_CSV}\n")

    print_stage4_summary(df, api_requests, strategy)


if __name__ == "__main__":
    main()
