"""
Year-balanced Media Cloud collection for AI + jobs/work coverage (2020–2026).

Collects up to 1,000 articles per calendar year via story_sample (random within
the date bucket). Falls back to story_list with sort_order='asc' when sample
fails or appears API-capped. Combines, deduplicates, and writes balanced outputs.

Does NOT overwrite Stage 1–4 files. Does not scrape URLs or call languages.

Run from the repository root:
    python scripts/collect_mediacloud_by_year.py
"""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

import pandas as pd
from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Paths and constants
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw"
PROCESSED_DIR = REPO_ROOT / "data" / "processed"

RAW_COMBINED = PROCESSED_DIR / "mediacloud_year_balanced_raw.csv"
CLEAN_OUTPUT = PROCESSED_DIR / "mediacloud_year_balanced_clean.csv"

TARGET_PER_YEAR = 1000
PAGE_SIZE = 1000
MAX_FALLBACK_PAGES = 2

# Suspected API sample caps — if story_sample returns exactly one of these, try asc list
SUSPECTED_SAMPLE_CAPS = frozenset({100, 200, 250, 500})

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

US_NATIONAL_COLLECTION_ID = 34412234

YEAR_BUCKETS: list[tuple[int, date, date]] = [
    (2020, date(2020, 1, 1), date(2020, 12, 31)),
    (2021, date(2021, 1, 1), date(2021, 12, 31)),
    (2022, date(2022, 1, 1), date(2022, 12, 31)),
    (2023, date(2023, 1, 1), date(2023, 12, 31)),
    (2024, date(2024, 1, 1), date(2024, 12, 31)),
    (2025, date(2025, 1, 1), date(2025, 12, 31)),
    (2026, date(2026, 1, 1), date(2026, 5, 29)),
]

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
    "collection_year_bucket",
    "source_file",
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


@dataclass
class YearCollectionResult:
    year: int
    rows: list[dict]
    api_requests: int
    method: str
    path: Path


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


def story_to_row(story: dict, year_bucket: int, source_file: str) -> dict:
    row = {col: None for col in CSV_COLUMNS}
    row["query_used"] = QUERY
    row["collection_year_bucket"] = year_bucket
    row["source_file"] = source_file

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


def _merge_stories(
    existing: list[dict],
    new_stories: list[dict],
    seen_keys: set[str],
    target: int,
) -> list[dict]:
    merged = list(existing)
    for story in new_stories:
        if len(merged) >= target:
            break
        key = _story_dedup_key(story)
        if key is not None and key in seen_keys:
            continue
        if key is not None:
            seen_keys.add(key)
        merged.append(story)
    return merged


def fetch_story_sample(search, start: date, end: date) -> tuple[list[dict], int]:
    stories = search.story_sample(
        QUERY,
        start,
        end,
        collection_ids=[US_NATIONAL_COLLECTION_ID],
        limit=TARGET_PER_YEAR,
    )
    return list(stories)[:TARGET_PER_YEAR], 1


def fetch_story_list_asc(
    search,
    start: date,
    end: date,
    seed_stories: list[dict],
) -> tuple[list[dict], int]:
    """Paginate oldest-first until target or pages exhausted."""
    seen_keys: set[str] = set()
    for story in seed_stories:
        key = _story_dedup_key(story)
        if key:
            seen_keys.add(key)

    all_stories = list(seed_stories)
    pagination_token = None
    api_requests = 0

    while len(all_stories) < TARGET_PER_YEAR and api_requests < MAX_FALLBACK_PAGES:
        page, pagination_token = search.story_list(
            QUERY,
            start,
            end,
            collection_ids=[US_NATIONAL_COLLECTION_ID],
            sort_order="asc",
            page_size=PAGE_SIZE,
            pagination_token=pagination_token,
        )
        api_requests += 1
        if not page:
            break
        all_stories = _merge_stories(all_stories, page, seen_keys, TARGET_PER_YEAR)
        if pagination_token is None:
            break

    return all_stories[:TARGET_PER_YEAR], api_requests


def should_use_fallback(sample_stories: list[dict], sample_error: Exception | None) -> bool:
    if sample_error is not None:
        return True
    n = len(sample_stories)
    if n >= TARGET_PER_YEAR:
        return False
    if n in SUSPECTED_SAMPLE_CAPS:
        return True
    return False


def collect_year_bucket(search, year: int, start: date, end: date) -> YearCollectionResult:
    source_file = f"year_{year}"
    path = RAW_DIR / f"mediacloud_year_{year}.csv"
    api_requests = 0
    method = "story_sample"
    stories: list[dict] = []
    sample_error: Exception | None = None

    print(f"\n--- Year {year} ({start} .. {end}) ---")

    try:
        stories, api_requests = fetch_story_sample(search, start, end)
        print(f"  story_sample returned {len(stories)} stories (1 API request)")
    except Exception as exc:
        sample_error = exc
        print(f"  story_sample failed: {exc}")

    if should_use_fallback(stories, sample_error):
        print(f"  Using story_list sort_order=asc fallback for {year}...")
        method = "story_list_asc"
        try:
            seed = [] if sample_error else stories
            extra_requests_start = api_requests
            stories, list_requests = fetch_story_list_asc(search, start, end, seed)
            api_requests = extra_requests_start + list_requests
            print(
                f"  Fallback collected {len(stories)} stories "
                f"({list_requests} story_list request(s))"
            )
        except Exception as exc:
            print(f"  Fallback also failed: {exc}", file=sys.stderr)
            if not stories:
                raise

    if len(stories) < TARGET_PER_YEAR:
        print(
            f"  Shortfall: {len(stories)} < {TARGET_PER_YEAR} "
            f"(index may have fewer matches for this year)"
        )

    rows = [story_to_row(s, year, source_file) for s in stories]
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=CSV_COLUMNS).to_csv(path, index=False)
    print(f"  Wrote {path} ({len(rows)} rows, method={method})")

    return YearCollectionResult(
        year=year,
        rows=rows,
        api_requests=api_requests,
        method=method,
        path=path,
    )


# ---------------------------------------------------------------------------
# Deduplication and derived fields (same rules as prepare_master_dataset.py)
# ---------------------------------------------------------------------------


def _is_present(value) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    return bool(str(value).strip())


def _normalize_title(title) -> str:
    if not _is_present(title):
        return ""
    return " ".join(str(title).strip().lower().split())


def _build_dedup_key(row: pd.Series) -> str:
    url = row.get("url")
    if _is_present(url):
        return f"url:{str(url).strip()}"

    article_id = row.get("article_id")
    if _is_present(article_id):
        return f"id:{str(article_id).strip()}"

    title = _normalize_title(row.get("title"))
    pub_date = row.get("publication_date")
    pub_str = "" if pd.isna(pub_date) else str(pub_date).strip()
    return f"title:{title}|{pub_str}"


def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["_dedup_key"] = df.apply(_build_dedup_key, axis=1)
    df_clean = df.drop_duplicates(subset=["_dedup_key"], keep="first")
    return df_clean.drop(columns=["_dedup_key"])


def add_derived_fields(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    dates = pd.to_datetime(df["publication_date"], errors="coerce")
    df["year"] = dates.dt.year
    df["month"] = dates.dt.to_period("M").astype(str)
    df.loc[dates.isna(), "month"] = pd.NA
    df["normalized_title"] = df["title"].map(_normalize_title)
    return df


def print_final_summary(
    year_results: list[YearCollectionResult],
    df_raw: pd.DataFrame,
    df_clean: pd.DataFrame,
    total_api_requests: int,
) -> None:
    collected_by_year = {r.year: len(r.rows) for r in year_results}
    retained_by_year = (
        df_clean["collection_year_bucket"].value_counts().sort_index().to_dict()
        if "collection_year_bucket" in df_clean.columns
        else {}
    )

    dates = pd.to_datetime(df_clean["publication_date"], errors="coerce").dropna()
    date_range = (
        f"{dates.min().date()} .. {dates.max().date()}" if not dates.empty else "N/A"
    )

    n_domains = df_clean["source_domain"].nunique()
    top_domains = df_clean["source_domain"].value_counts().head(15)

    print("\n" + "=" * 60)
    print("YEAR-BALANCED COLLECTION SUMMARY")
    print("=" * 60)

    print("\nRows collected per year (raw yearly files):")
    for year, _start, _end in YEAR_BUCKETS:
        count = collected_by_year.get(year, 0)
        method = next((r.method for r in year_results if r.year == year), "n/a")
        print(f"  {year}: {count} (method={method})")

    print("\nRows retained per year after deduplication:")
    for year, _start, _end in YEAR_BUCKETS:
        count = int(retained_by_year.get(year, 0))
        print(f"  {year}: {count}")

    removed = len(df_raw) - len(df_clean)
    print(f"\nTotal raw rows (stacked): {len(df_raw)}")
    print(f"Total unique rows (clean): {len(df_clean)}")
    print(f"Duplicates removed: {removed}")
    print(f"Date range (clean): {date_range}")
    print(f"Unique source domains: {n_domains}")
    print("\nTop 15 source domains:")
    for domain, count in top_domains.items():
        print(f"  {domain}: {count}")

    print(f"\nEstimated API requests used: {total_api_requests}")
    print("\nDataset roles:")
    print("  PRIMARY (historical 2020–2026): mediacloud_year_balanced_clean.csv")
    print(
        "  Recent-news slice (unchanged): mediacloud_clean_combined.csv "
        "(Stage 3/4 pagination)"
    )
    print("=" * 60)


def main() -> None:
    api_key = load_api_key()
    import mediacloud.api

    search = mediacloud.api.SearchApi(api_key)

    print("Year-balanced Media Cloud collection")
    print(f"  Collection: US National Online News (id={US_NATIONAL_COLLECTION_ID})")
    print(f"  Target per year: {TARGET_PER_YEAR}")
    print(f"  Does not overwrite Stage 1–4 files\n")

    year_results: list[YearCollectionResult] = []
    total_api_requests = 0

    for year, start, end in YEAR_BUCKETS:
        result = collect_year_bucket(search, year, start, end)
        year_results.append(result)
        total_api_requests += result.api_requests

    frames = [pd.read_csv(r.path) for r in year_results]
    df_raw = pd.concat(frames, ignore_index=True, sort=False)

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df_raw.to_csv(RAW_COMBINED, index=False)
    print(f"\nWrote combined raw: {RAW_COMBINED} ({len(df_raw)} rows)")

    df_clean = deduplicate(df_raw)
    df_clean = add_derived_fields(df_clean)
    df_clean.to_csv(CLEAN_OUTPUT, index=False)
    print(f"Wrote clean deduped: {CLEAN_OUTPUT} ({len(df_clean)} rows)")

    print_final_summary(year_results, df_raw, df_clean, total_api_requests)


if __name__ == "__main__":
    main()
