"""
Evaluate Media Cloud for the AI-and-jobs news project (2020–2026).

This script is NOT a full data collector. It runs a small test search,
prints what fields the API returns, and saves 20 sample rows to CSV so you
can decide whether Media Cloud fits your visualization before building pipelines.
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
# 1. Configuration — paths, search query, date range, and output columns
# ---------------------------------------------------------------------------

# Project root = parent of the scripts/ folder (run from repo root)
REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_test_fields.csv"

# Boolean search: AI-related terms AND jobs/work-related terms
QUERY = (
    '("artificial intelligence" OR "generative AI" OR ChatGPT OR '
    '"large language model" OR LLM OR automation OR "machine learning") '
    "AND "
    "(jobs OR employment OR workers OR workplace OR workforce OR hiring OR "
    'layoffs OR "job cuts" OR productivity OR skills OR reskilling OR upskilling '
    'OR wages OR "job market")'
)

START_DATE = date(2020, 1, 1)
END_DATE = date(2026, 5, 29)

# US National Online News collection (scopes results to U.S. national online news)
US_NATIONAL_COLLECTION_ID = 34412234
SAMPLE_SIZE = 20

# Columns we want in the CSV; some may stay empty if the API does not provide them
EXPECTED_CSV_COLUMNS = [
    "article_id",
    "title",
    "url",
    "publication_date",
    "source_name",
    "source_domain",
    "language",
    "country",
    "media_type",
    "snippet",
    "description",
    "full_text_available",
    "query_used",
]

# These columns are not on standard story_sample payloads (always empty in CSV)
NOT_ON_STORY_PAYLOAD = ("country", "media_type", "snippet", "description")

# Maps our CSV column names to Media Cloud story dict keys (when available)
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
        host = urlparse(url).netloc
        return host or None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# 2. Load secrets — API key from .env in the project root
# ---------------------------------------------------------------------------


def load_api_key() -> str:
    load_dotenv(REPO_ROOT / ".env")
    api_key = os.getenv("MEDIACLOUD_API_KEY", "").strip()
    if not api_key or api_key == "your_key_here":
        print(
            "Error: MEDIACLOUD_API_KEY is missing.\n"
            "  1. Copy .env.example to .env\n"
            "  2. Add your key from https://search.mediacloud.org/\n"
            "  3. Run this script again from the repository root.",
            file=sys.stderr,
        )
        sys.exit(1)
    return api_key


# ---------------------------------------------------------------------------
# 3–5. Connect to Media Cloud, count matches, fetch a sample
# ---------------------------------------------------------------------------


def fetch_stories(api_key: str):
    import mediacloud.api

    search = mediacloud.api.SearchApi(api_key)
    collection_ids = [US_NATIONAL_COLLECTION_ID]

    print("Querying Media Cloud (this may take 1–2 minutes due to rate limits)...\n")
    print(f"  Query: {QUERY[:80]}...")
    print(f"  Dates: {START_DATE} to {END_DATE}")
    print(f"  Collection: US National Online News (id={US_NATIONAL_COLLECTION_ID})\n")

    total_count = search.story_count(
        QUERY,
        START_DATE,
        END_DATE,
        collection_ids=collection_ids,
    )
    print(f"Total matching articles (story_count): {total_count:,}\n")

    stories = search.story_sample(
        QUERY,
        START_DATE,
        END_DATE,
        collection_ids=collection_ids,
        limit=SAMPLE_SIZE,
    )
    print(f"Received {len(stories)} sample stories (requested {SAMPLE_SIZE}).\n")

    # Optional: language breakdown for the same query (third API call)
    language_breakdown = None
    try:
        language_breakdown = search.languages(
            QUERY,
            START_DATE,
            END_DATE,
            collection_ids=collection_ids,
            limit=10,
        )
    except Exception as exc:
        print(f"Note: could not fetch language breakdown ({exc}).\n")

    return total_count, stories, language_breakdown


# ---------------------------------------------------------------------------
# 6. Inspect raw API fields and normalize rows for the CSV
# ---------------------------------------------------------------------------


def inspect_raw_fields(stories: list) -> set[str]:
    """Print keys returned by the API and return the union of all keys."""
    if not stories:
        print("No stories returned — cannot inspect field names.\n")
        return set()

    print("--- Raw API field names ---")
    print(f"First story keys: {sorted(stories[0].keys())}\n")

    all_keys: set[str] = set()
    for story in stories:
        all_keys.update(story.keys())
    print(f"All unique keys across {len(stories)} stories:")
    for key in sorted(all_keys):
        print(f"  - {key}")
    print()
    return all_keys


def normalize_story(story: dict) -> tuple[dict, list[str]]:
    """
    Build one CSV row from a Media Cloud story dict.
    Returns the row and a list of expected columns that could not be filled from the API.
    """
    missing: list[str] = []
    row: dict = {col: None for col in EXPECTED_CSV_COLUMNS}
    row["query_used"] = QUERY
    # Media Cloud does not provide full article text in standard search (copyright)
    row["full_text_available"] = False

    for csv_col, api_key in API_FIELD_MAP.items():
        value = story.get(api_key)
        if value is None and csv_col not in missing:
            missing.append(csv_col)
        row[csv_col] = value

    # publication_date: API may return a date object
    pub = row.get("publication_date")
    if pub is not None:
        row["publication_date"] = pub.isoformat() if hasattr(pub, "isoformat") else str(pub)

    # Prefer hostname from story URL; fall back to media_url
    domain = _domain_from_url(story.get("url")) or _domain_from_url(story.get("media_url"))
    if domain:
        row["source_domain"] = domain
    elif "source_domain" in missing or row.get("source_domain") is None:
        if "source_domain" not in missing:
            missing.append("source_domain")

    for absent_col in NOT_ON_STORY_PAYLOAD:
        row[absent_col] = None

    return row, missing


def fields_missing_from_api(df: pd.DataFrame, raw_keys: set[str]) -> list[str]:
    """Expected CSV columns that the API did not supply (for the summary)."""
    missing = list(NOT_ON_STORY_PAYLOAD)
    for csv_col, api_key in API_FIELD_MAP.items():
        if api_key not in raw_keys:
            missing.append(csv_col)
        elif df[csv_col].isna().all():
            missing.append(csv_col)
    return sorted(set(missing))


def stories_to_dataframe(stories: list) -> pd.DataFrame:
    rows = [normalize_story(story)[0] for story in stories]
    return pd.DataFrame(rows, columns=EXPECTED_CSV_COLUMNS)


# ---------------------------------------------------------------------------
# 7. Save CSV
# ---------------------------------------------------------------------------


def save_csv(df: pd.DataFrame) -> Path:
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)
    return OUTPUT_CSV


# ---------------------------------------------------------------------------
# 8. Summary for beginners
# ---------------------------------------------------------------------------


def print_summary(
    df: pd.DataFrame,
    total_count: int,
    stories: list,
    fields_always_missing: list[str],
    language_breakdown,
) -> None:
    print("=" * 60)
    print("EVALUATION SUMMARY")
    print("=" * 60)
    print(f"Results saved: {len(df)} rows -> {OUTPUT_CSV}")
    print(f"CSV columns: {list(df.columns)}")
    print(f"Expected fields not provided by API (left empty): {fields_always_missing}")
    print()
    print("Date filtering:")
    print(f"  Requested range: {START_DATE} to {END_DATE}")
    print("  Status: Applied via story_count / story_sample start_date and end_date.")
    if df["publication_date"].notna().any():
        print(f"  Sample publication_date range in CSV: "
              f"{df['publication_date'].min()} .. {df['publication_date'].max()}")
    print()
    print("U.S. / English filtering:")
    print(f"  U.S. scope: collection_ids=[{US_NATIONAL_COLLECTION_ID}] (US National Online News)")
    en_in_sample = (df["language"] == "en").sum() if "language" in df.columns else 0
    print(f"  English in sample: {en_in_sample} of {len(df)} stories have language='en'")
    if language_breakdown:
        print("  Top languages in full match set (from languages()):")
        for entry in language_breakdown[:5]:
            lang = entry.get("language", "?")
            val = entry.get("value", entry.get("count", "?"))
            print(f"    - {lang}: {val}")
    print()
    print(f"Total matches for this query (all years in range): {total_count:,}")
    print("=" * 60)


def main() -> None:
    api_key = load_api_key()
    total_count, stories, language_breakdown = fetch_stories(api_key)

    raw_keys = inspect_raw_fields(stories)

    df = stories_to_dataframe(stories)
    fields_always_missing = fields_missing_from_api(df, raw_keys)
    if len(df) > 0:
        print("First 5 rows (preview):")
        print(df.head().to_string())
        print()

    out_path = save_csv(df)
    print(f"Wrote CSV: {out_path}\n")

    print_summary(
        df, total_count, stories, fields_always_missing, language_breakdown
    )


if __name__ == "__main__":
    main()
