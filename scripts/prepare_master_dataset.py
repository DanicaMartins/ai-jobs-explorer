"""
Prepare the master analysis dataset from Media Cloud stage CSV exports.

This script does NOT call the Media Cloud API or scrape article URLs.
It only reads local files, combines them, deduplicates, and adds simple derived columns.

Run from the repository root:
    python scripts/prepare_master_dataset.py

Outputs:
    data/processed/mediacloud_combined_raw.csv   — all stages stacked (with duplicates)
    data/processed/mediacloud_clean_combined.csv — deduplicated + year, month, normalized_title
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Paths — all paths are relative to the project root (parent of scripts/)
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent

# (file path, value for source_file column when that column is missing)
STAGE_FILES: list[tuple[Path, str]] = [
    (REPO_ROOT / "data" / "raw" / "mediacloud_stage1_20.csv", "stage1"),
    (REPO_ROOT / "data" / "raw" / "mediacloud_stage2_200.csv", "stage2"),
    (REPO_ROOT / "data" / "raw" / "mediacloud_stage3_5000.csv", "stage3"),
    (REPO_ROOT / "data" / "raw" / "mediacloud_stage4_5000.csv", "stage4"),
]

RAW_OUTPUT = REPO_ROOT / "data" / "processed" / "mediacloud_combined_raw.csv"
CLEAN_OUTPUT = REPO_ROOT / "data" / "processed" / "mediacloud_clean_combined.csv"


# ---------------------------------------------------------------------------
# Helpers for deduplication and data quality checks
# ---------------------------------------------------------------------------


def _is_present(value) -> bool:
    """True if a cell has a usable non-empty value."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    return bool(str(value).strip())


def _normalize_title(title) -> str:
    """Lowercase and collapse whitespace — used for dedup fallback and normalized_title."""
    if not _is_present(title):
        return ""
    return " ".join(str(title).strip().lower().split())


def _build_dedup_key(row: pd.Series) -> str:
    """
    One deduplication key per row, with priority:
      1. url (if present)
      2. article_id (if url is missing)
      3. normalized title + publication_date (if both above are missing)
    """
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
    """Drop duplicate articles; keep the first row (earliest stage in load order)."""
    df = df.copy()
    df["_dedup_key"] = df.apply(_build_dedup_key, axis=1)
    df_clean = df.drop_duplicates(subset=["_dedup_key"], keep="first")
    return df_clean.drop(columns=["_dedup_key"])


def add_derived_fields(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add columns for analysis: year, month (YYYY-MM), normalized_title.
    Applied only to the clean master file (after deduplication).
    """
    df = df.copy()
    dates = pd.to_datetime(df["publication_date"], errors="coerce")
    df["year"] = dates.dt.year
    # Period string like "2024-03" is easy to group by in pandas/plots
    df["month"] = dates.dt.to_period("M").astype(str)
    df.loc[dates.isna(), "month"] = pd.NA
    df["normalized_title"] = df["title"].map(_normalize_title)
    return df


# ---------------------------------------------------------------------------
# Load stage CSVs and combine into one raw dataframe
# ---------------------------------------------------------------------------


def load_all_stages() -> tuple[pd.DataFrame, dict[str, int]]:
    """
    Read every stage file that exists.
    Returns the combined dataframe and a dict of row counts per stage label.
    """
    frames: list[pd.DataFrame] = []
    counts: dict[str, int] = {}

    for path, label in STAGE_FILES:
        if not path.is_file():
            print(f"Warning: not found, skipping — {path}")
            counts[label] = 0
            continue

        df = pd.read_csv(path)
        # Track which collection stage each row came from (if not already in the CSV)
        if "source_file" not in df.columns:
            df["source_file"] = label

        frames.append(df)
        counts[label] = len(df)
        print(f"  Loaded {path.name}: {len(df)} rows ({label})")

    if not frames:
        print(
            "Error: no stage CSV files found. Run the Media Cloud collection scripts first.",
            file=sys.stderr,
        )
        sys.exit(1)

    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined, counts


# ---------------------------------------------------------------------------
# Summary report (printed to the terminal)
# ---------------------------------------------------------------------------


def count_missing(df: pd.DataFrame) -> tuple[int, int, int]:
    """Count rows with missing title, publication_date, or url."""
    missing_title = (~df["title"].apply(_is_present)).sum() if "title" in df.columns else len(df)

    dates = pd.to_datetime(df["publication_date"], errors="coerce")
    missing_date = dates.isna().sum() if "publication_date" in df.columns else len(df)

    missing_url = (~df["url"].apply(_is_present)).sum() if "url" in df.columns else len(df)

    return int(missing_title), int(missing_date), int(missing_url)


def print_summary(
    stage_counts: dict[str, int],
    df_raw: pd.DataFrame,
    df_clean: pd.DataFrame,
) -> None:
    removed = len(df_raw) - len(df_clean)

    dates = pd.to_datetime(df_clean["publication_date"], errors="coerce").dropna()
    if dates.empty:
        date_range = "N/A"
    else:
        date_range = f"{dates.min().date()} .. {dates.max().date()}"

    n_unique_domains = df_clean["source_domain"].nunique() if "source_domain" in df_clean.columns else 0
    top_domains = (
        df_clean["source_domain"].value_counts().head(15)
        if "source_domain" in df_clean.columns
        else pd.Series(dtype=int)
    )

    missing_title, missing_date, missing_url = count_missing(df_clean)

    print("=" * 60)
    print("MASTER DATASET PREPARATION SUMMARY")
    print("=" * 60)
    print("Raw rows loaded from each stage:")
    for label in ["stage1", "stage2", "stage3", "stage4"]:
        n = stage_counts.get(label, 0)
        status = "skipped (file missing)" if n == 0 else str(n)
        print(f"  - {label}: {status}")
    print()
    print(f"Total rows before deduplication: {len(df_raw)}")
    print(f"Total rows after deduplication: {len(df_clean)}")
    print(f"Duplicates removed: {removed}")
    print(f"Date range: {date_range}")
    print(f"Unique source domains: {n_unique_domains}")
    print("Top 15 source domains:")
    for domain, count in top_domains.items():
        print(f"  {domain}: {count}")
    print(f"Missing title count: {missing_title}")
    print(f"Missing date count: {missing_date}")
    print(f"Missing URL count: {missing_url}")
    print()
    print("Files written:")
    print(f"  Raw combined:  {RAW_OUTPUT}")
    print(f"  Clean master:  {CLEAN_OUTPUT}")
    print("=" * 60)


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------


def main() -> None:
    print("Loading stage CSV files...\n")
    df_raw, stage_counts = load_all_stages()
    print(f"\nCombined raw total: {len(df_raw)} rows\n")

    RAW_OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    df_raw.to_csv(RAW_OUTPUT, index=False)
    print(f"Wrote raw combined file: {RAW_OUTPUT}\n")

    print("Deduplicating...")
    df_clean = deduplicate(df_raw)
    df_clean = add_derived_fields(df_clean)
    df_clean.to_csv(CLEAN_OUTPUT, index=False)
    print(f"Wrote clean master file: {CLEAN_OUTPUT}\n")

    print_summary(stage_counts, df_raw, df_clean)


if __name__ == "__main__":
    main()
