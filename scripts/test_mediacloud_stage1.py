"""
STAGE 1 ONLY — do not use this script for full data collection.

This is step 1 of a staged Media Cloud pipeline (you have ~4,000 API requests/week):

  Stage 1:  20 articles   — inspect fields and relevance        (this script, 1 API call)
  Stage 2:  200 articles  — validate the search query
  Stage 3:  1,000 articles — test cleaning and first charts
  Stage 4:  5,000–20,000  — only if data quality looks good

Stage 1 uses exactly ONE call: SearchApi.story_sample(limit=20).
It does NOT call story_count, languages, or pagination.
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
# Configuration
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage1_20.csv"

# One HTTP request for this script (story_sample only)
API_REQUESTS_USED = 1

SAMPLE_SIZE = 20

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

# US National Online News — limits sources to U.S. national online news
US_NATIONAL_COLLECTION_ID = 34412234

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
    "query_used",
]

# Not returned on standard story_sample payloads
NOT_ON_STORY_PAYLOAD = ("country", "media_type", "snippet", "description")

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
# Load API key from .env (never commit .env to git)
# ---------------------------------------------------------------------------


def _debug_log(hypothesis_id: str, location: str, message: str, data: dict) -> None:
    # #region agent log
    import json
    import time

    log_path = REPO_ROOT / ".cursor" / "debug-2b702b.log"
    payload = {
        "sessionId": "2b702b",
        "hypothesisId": hypothesis_id,
        "location": location,
        "message": message,
        "data": data,
        "timestamp": int(time.time() * 1000),
    }
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(payload) + "\n")
    except OSError:
        pass
    # #endregion


def load_api_key() -> str:
    env_path = REPO_ROOT / ".env"
    # #region agent log — H-A/H-D: path and existence
    _debug_log(
        "H-A",
        "test_mediacloud_stage1.py:load_api_key",
        "env path resolution",
        {
            "repo_root": str(REPO_ROOT),
            "env_path": str(env_path),
            "env_exists": env_path.is_file(),
            "cwd": os.getcwd(),
            "script_file": str(Path(__file__).resolve()),
        },
    )
    # #endregion

    dotenv_loaded = load_dotenv(env_path)
    api_key = os.getenv("MEDIACLOUD_API_KEY", "").strip()

    # #region agent log — H-B/H-C/H-E: load result without secret
    _debug_log(
        "H-B",
        "test_mediacloud_stage1.py:load_api_key",
        "after load_dotenv",
        {
            "variable_name": "MEDIACLOUD_API_KEY",
            "load_dotenv_returned": dotenv_loaded,
            "key_in_environ": "MEDIACLOUD_API_KEY" in os.environ,
            "key_nonempty": bool(api_key),
            "key_length": len(api_key),
            "is_placeholder": api_key == "your_key_here",
        },
    )
    # #endregion

    if not api_key or api_key == "your_key_here":
        example_path = REPO_ROOT / ".env.example"
        example_hint = ""
        if example_path.is_file():
            load_dotenv(example_path, override=False)
            example_val = os.getenv("MEDIACLOUD_API_KEY", "").strip()
            if example_val and example_val != "your_key_here":
                example_hint = (
                    "\n  A real key appears to be in .env.example, but this script reads .env only.\n"
                    "  Copy your key into .env (or run: cp .env.example .env if .env is still a placeholder)."
                )
            # #region agent log — H-C: placeholder in .env, key only in example
            _debug_log(
                "H-C",
                "test_mediacloud_stage1.py:load_api_key",
                "rejecting key",
                {
                    "reason": "placeholder_or_empty",
                    "example_file_has_real_key": bool(example_val and example_val != "your_key_here"),
                },
            )
            # #endregion

        print(
            "Error: MEDIACLOUD_API_KEY is missing or still set to the placeholder in .env\n"
            f"  Expected file: {env_path}\n"
            "  Variable name: MEDIACLOUD_API_KEY\n"
            "  Add your key from https://search.mediacloud.org/ and run again."
            f"{example_hint}",
            file=sys.stderr,
        )
        sys.exit(1)
    return api_key


# ---------------------------------------------------------------------------
# Single API call: story_sample (max 20 articles)
# ---------------------------------------------------------------------------


def fetch_sample(api_key: str) -> list:
    import mediacloud.api

    search = mediacloud.api.SearchApi(api_key)
    print("Stage 1: one story_sample request (limit=20)...")
    print(f"  Dates: {START_DATE} to {END_DATE}")
    print(f"  Collection: US National Online News (id={US_NATIONAL_COLLECTION_ID})\n")

    stories = search.story_sample(
        QUERY,
        START_DATE,
        END_DATE,
        collection_ids=[US_NATIONAL_COLLECTION_ID],
        limit=SAMPLE_SIZE,
    )
    # Safety cap — never keep more than 20 rows
    return stories[:SAMPLE_SIZE]


# ---------------------------------------------------------------------------
# Map API records to CSV rows
# ---------------------------------------------------------------------------


def collect_raw_keys(stories: list) -> set[str]:
    keys: set[str] = set()
    for story in stories:
        keys.update(story.keys())
    return keys


def story_to_row(story: dict) -> dict:
    row = {col: None for col in EXPECTED_CSV_COLUMNS}
    row["query_used"] = QUERY

    for csv_col, api_key in API_FIELD_MAP.items():
        row[csv_col] = story.get(api_key)

    pub = row.get("publication_date")
    if pub is not None and hasattr(pub, "isoformat"):
        row["publication_date"] = pub.isoformat()

    domain = _domain_from_url(story.get("url")) or _domain_from_url(story.get("media_url"))
    if domain:
        row["source_domain"] = domain

    for col in NOT_ON_STORY_PAYLOAD:
        row[col] = None

    return row


def fields_missing_from_api(raw_keys: set[str], df: pd.DataFrame) -> list[str]:
    missing = list(NOT_ON_STORY_PAYLOAD)
    for csv_col, api_key in API_FIELD_MAP.items():
        if api_key not in raw_keys:
            missing.append(csv_col)
        elif df[csv_col].isna().all():
            missing.append(csv_col)
    return sorted(set(missing))


def check_date_filtering(df: pd.DataFrame) -> tuple[bool, str]:
    if df["publication_date"].isna().all():
        return False, "No publication_date values in sample to verify."
    dates = pd.to_datetime(df["publication_date"], errors="coerce").dropna()
    if dates.empty:
        return False, "Could not parse publication_date values."
    min_d, max_d = dates.min().date(), dates.max().date()
    in_range = (min_d >= START_DATE) and (max_d <= END_DATE)
    detail = f"Sample dates {min_d} .. {max_d}; requested {START_DATE} .. {END_DATE}."
    return in_range, detail


def check_english_filtering(df: pd.DataFrame) -> tuple[bool, str]:
    if "language" not in df.columns or df["language"].isna().all():
        return False, "No language field in sample."
    en_count = (df["language"] == "en").sum()
    total = len(df)
    ok = en_count == total
    detail = (
        f"U.S. scope via collection {US_NATIONAL_COLLECTION_ID}; "
        f"{en_count}/{total} stories have language='en'."
    )
    return ok, detail


def print_summary(
    df: pd.DataFrame,
    raw_keys: set[str],
    missing_cols: list[str],
    date_ok: bool,
    date_detail: str,
    english_ok: bool,
    english_detail: str,
) -> None:
    print("=" * 60)
    print("STAGE 1 SUMMARY")
    print("=" * 60)
    print(f"1. Articles saved: {len(df)} -> {OUTPUT_CSV}")
    print(f"2. Available columns from Media Cloud API: {sorted(raw_keys)}")
    print(f"3. Missing expected columns (empty in CSV): {missing_cols}")
    print(f"4. Date filtering worked: {date_ok} — {date_detail}")
    print(f"5. U.S./English filtering worked: {english_ok} — {english_detail}")
    print(f"6. Approximate API requests used: {API_REQUESTS_USED}")
    print("=" * 60)


def main() -> None:
    api_key = load_api_key()
    stories = fetch_sample(api_key)
    raw_keys = collect_raw_keys(stories)

    print("--- Available API field names ---")
    if stories:
        print(f"First story: {sorted(stories[0].keys())}")
    print(f"All keys in sample: {sorted(raw_keys)}\n")

    df = pd.DataFrame([story_to_row(s) for s in stories], columns=EXPECTED_CSV_COLUMNS)
    missing_cols = fields_missing_from_api(raw_keys, df)

    print("--- Missing expected fields ---")
    print(missing_cols if missing_cols else "(none — all expected columns populated)")
    print()

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    date_ok, date_detail = check_date_filtering(df)
    english_ok, english_detail = check_english_filtering(df)
    print_summary(df, raw_keys, missing_cols, date_ok, date_detail, english_ok, english_detail)


if __name__ == "__main__":
    main()
