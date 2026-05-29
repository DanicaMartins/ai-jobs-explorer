"""
STAGE 3 ONLY — do not use this script for the full final harvest.

Step 3 of the staged Media Cloud pipeline (~4,000 API requests/week):

  Stage 1:  20 articles    — inspect fields and relevance     (1 API call)
  Stage 2:  200 articles   — validate the search query        (1 API call)
  Stage 3:  5,000 articles — larger sample for cleaning/viz   (this script, ~5 API calls)
  Stage 4:  5,000 more articles — next pages of same query      (~5–10 API calls)

This script collects title-and-metadata only (no snippet/description, no URL scraping).
It uses paginated story_list (page_size=1000, up to 5 pages) — NOT story_sample.
It does NOT call story_count, languages, or fetch article pages.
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
# Configuration — must match Stage 1 and Stage 2 query and filters
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage3_5000.csv"
# Written when Stage 3 stops with more pages available (for Stage 4 resume)
RESUME_TOKEN_PATH = REPO_ROOT / "data" / "raw" / "mediacloud_stage3_resume_token.txt"

TARGET_SIZE = 5000
PAGE_SIZE = 1000
MAX_PAGES = 5  # 5 pages × 1000 rows = up to 5,000 articles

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
    """Extract hostname from a URL string for source_domain."""
    if not url:
        return None
    try:
        return urlparse(url).netloc or None
    except Exception:
        return None


def _story_dedup_key(story: dict) -> str | None:
    """Build a key for in-run dedup: url first, then article id."""
    url = story.get("url")
    if url and str(url).strip():
        return f"url:{str(url).strip()}"
    story_id = story.get("id")
    if story_id and str(story_id).strip():
        return f"id:{str(story_id).strip()}"
    return None


# ---------------------------------------------------------------------------
# Load API key from .env (never commit .env to git)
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


# ---------------------------------------------------------------------------
# Paginated story_list: up to 5 API calls, page_size=1000 each
# ---------------------------------------------------------------------------


def save_resume_token(token: str | None) -> None:
    """Save pagination cursor for Stage 4 (same query; token may expire)."""
    if not token or not str(token).strip():
        return
    RESUME_TOKEN_PATH.parent.mkdir(parents=True, exist_ok=True)
    RESUME_TOKEN_PATH.write_text(str(token).strip(), encoding="utf-8")


def fetch_stories_paginated(api_key: str) -> tuple[list[dict], int, str | None]:
    import mediacloud.api

    search = mediacloud.api.SearchApi(api_key)
    print("Stage 3: paginated story_list (page_size=1000, up to 5 pages)...")
    print(f"  Dates: {START_DATE} to {END_DATE}")
    print(f"  Collection: US National Online News (id={US_NATIONAL_COLLECTION_ID})")
    print(f"  Target: {TARGET_SIZE} articles\n")

    all_stories: list[dict] = []
    seen_keys: set[str] = set()
    pagination_token = None
    api_requests = 0

    while len(all_stories) < TARGET_SIZE and api_requests < MAX_PAGES:
        page_num = api_requests + 1
        print(f"  Request {page_num}/{MAX_PAGES}...", flush=True)

        page, pagination_token = search.story_list(
            QUERY,
            START_DATE,
            END_DATE,
            collection_ids=[US_NATIONAL_COLLECTION_ID],
            page_size=PAGE_SIZE,
            pagination_token=pagination_token,
        )
        api_requests += 1

        if not page:
            print("  (empty page — stopping)")
            break

        added = 0
        for story in page:
            if len(all_stories) >= TARGET_SIZE:
                break
            key = _story_dedup_key(story)
            if key is not None and key in seen_keys:
                continue
            if key is not None:
                seen_keys.add(key)
            all_stories.append(story)
            added += 1

        print(f"  Received {len(page)} rows, kept {added} new (total {len(all_stories)})")

        if pagination_token is None:
            print("  (no pagination token — no more pages)")
            break

    return all_stories[:TARGET_SIZE], api_requests, pagination_token


# ---------------------------------------------------------------------------
# Build CSV rows from API story dicts (same shape as Stage 2)
# ---------------------------------------------------------------------------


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


def print_stage3_summary(df: pd.DataFrame, api_requests: int, resume_token: str | None) -> None:
    en_count = (df["language"] == "en").sum() if "language" in df.columns else 0
    shortfall = len(df) < TARGET_SIZE

    print("=" * 60)
    print("STAGE 3 COLLECTION SUMMARY")
    print("=" * 60)
    print(f"1. Stage 3 raw rows saved: {len(df)} -> {OUTPUT_CSV}")
    print(f"2. Estimated API requests used: {api_requests}")
    print(f"3. Fewer than 5,000 rows returned: {shortfall}")
    print(f"   (English in sample: {en_count}/{len(df)} with language='en')")
    if resume_token:
        print(f"4. Resume token saved for Stage 4: {RESUME_TOKEN_PATH}")
    else:
        print("4. Resume token saved for Stage 4: (none — no more pages in index)")
    print("=" * 60)
    print("\nNext step: python scripts/test_mediacloud_stage4.py")


def main() -> None:
    api_key = load_api_key()
    stories, api_requests, resume_token = fetch_stories_paginated(api_key)
    print(f"\nCollected {len(stories)} stories from Media Cloud.\n")

    df = pd.DataFrame([story_to_row(s) for s in stories], columns=CSV_COLUMNS)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    save_resume_token(resume_token)
    print_stage3_summary(df, api_requests, resume_token)


if __name__ == "__main__":
    main()
