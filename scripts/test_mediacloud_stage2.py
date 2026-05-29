"""
STAGE 2 ONLY — do not use this script for full data collection.

Step 2 of the staged Media Cloud pipeline (~4,000 API requests/week):

  Stage 1:  20 articles   — inspect fields and relevance     (1 API call)
  Stage 2:  200 articles  — validate the search query        (this script, 1 API call)
  Stage 3:  1,000 articles — cleaning and first visualizations
  Stage 4:  5,000–20,000  — only if data quality is good

This script collects title-and-metadata only (no snippet/description, no URL scraping).
It uses exactly ONE call: SearchApi.story_sample(limit=200).
It does NOT call story_count, languages, story_list pagination, or fetch article pages.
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
# Configuration — must match Stage 1 query and filters
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage2_200.csv"

API_REQUESTS_USED = 1
SAMPLE_SIZE = 200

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


# ---------------------------------------------------------------------------
# Single API call: story_sample (up to 200 articles)
# ---------------------------------------------------------------------------


def fetch_sample(api_key: str) -> list:
    import mediacloud.api

    search = mediacloud.api.SearchApi(api_key)
    print("Stage 2: one story_sample request (limit=200)...")
    print(f"  Dates: {START_DATE} to {END_DATE}")
    print(f"  Collection: US National Online News (id={US_NATIONAL_COLLECTION_ID})\n")

    stories = search.story_sample(
        QUERY,
        START_DATE,
        END_DATE,
        collection_ids=[US_NATIONAL_COLLECTION_ID],
        limit=SAMPLE_SIZE,
    )
    return stories[:SAMPLE_SIZE]


# ---------------------------------------------------------------------------
# Build CSV rows from API story dicts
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

    # Not provided on story_sample payloads
    row["country"] = None
    row["media_type"] = None

    return row


# ---------------------------------------------------------------------------
# Save CSV and print validation summary (no extra API calls)
# ---------------------------------------------------------------------------


def print_validation_summary(df: pd.DataFrame) -> None:
    n_articles = len(df)
    n_unique_urls = df["url"].nunique()
    duplicate_urls = n_articles - n_unique_urls

    dates = pd.to_datetime(df["publication_date"], errors="coerce").dropna()
    if dates.empty:
        date_range = "N/A (no parseable publication_date)"
    else:
        date_range = f"{dates.min().date()} .. {dates.max().date()}"

    n_unique_domains = df["source_domain"].nunique()
    top_domains = df["source_domain"].value_counts().head(10)

    en_count = (df["language"] == "en").sum() if "language" in df.columns else 0

    print("=" * 60)
    print("STAGE 2 VALIDATION SUMMARY")
    print("=" * 60)
    print(f"1. Number of articles saved: {n_articles}")
    print(f"2. Number of unique URLs: {n_unique_urls}")
    print(f"3. Date range in returned data: {date_range}")
    print(f"   (requested {START_DATE} .. {END_DATE})")
    print(f"4. Number of unique source domains: {n_unique_domains}")
    print("5. Top 10 source domains:")
    for domain, count in top_domains.items():
        print(f"     {domain}: {count}")
    print(f"6. Number of duplicate URLs: {duplicate_urls}")
    print(f"7. Estimated API requests used: {API_REQUESTS_USED}")
    print(f"   (English in sample: {en_count}/{n_articles} with language='en')")
    print("=" * 60)


def main() -> None:
    api_key = load_api_key()
    stories = fetch_sample(api_key)
    print(f"Received {len(stories)} stories from Media Cloud.\n")

    df = pd.DataFrame([story_to_row(s) for s in stories], columns=CSV_COLUMNS)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    print_validation_summary(df)


if __name__ == "__main__":
    main()
