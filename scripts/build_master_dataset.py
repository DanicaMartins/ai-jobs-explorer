"""
Build the master analysis dataset from the year-balanced corpus + relevance audit.

Merges mediacloud_year_balanced_clean.csv with relevance_audit_year_balanced.csv
into a single source-of-truth file for analysis and visualizations.

No API calls, no URL scraping, no new data collection.

Run from the repository root:
    python scripts/build_master_dataset.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
INPUT_CLEAN = REPO_ROOT / "data" / "processed" / "mediacloud_year_balanced_clean.csv"
INPUT_AUDIT = REPO_ROOT / "data" / "processed" / "relevance_audit_year_balanced.csv"
OUTPUT_CSV = REPO_ROOT / "data" / "processed" / "ai_jobs_master_dataset.csv"

METADATA_COLS = [
    "article_id",
    "title",
    "url",
    "publication_date",
    "year",
    "month",
    "source_name",
    "source_domain",
    "collection_year_bucket",
    "normalized_title",
]

RELEVANCE_COLS = [
    "relevance_score",
    "relevance_label",
    "keep_for_visualization",
]

SIGNAL_COLS = [
    "ai_signals",
    "work_signals",
    "noise_flags",
    "relevance_reason",
]

PLACEHOLDER_COLS = [
    "topic",
    "topic_confidence",
    "frame",
    "frame_confidence",
    "sentiment",
    "sentiment_confidence",
]

MASTER_COLS = METADATA_COLS + RELEVANCE_COLS + SIGNAL_COLS + PLACEHOLDER_COLS

# Merged from audit except keep_for_visualization — derived from relevance_label below
AUDIT_MERGE_COLS = [c for c in RELEVANCE_COLS + SIGNAL_COLS if c != "keep_for_visualization"]

KEEP_LABELS = frozenset({"high_relevance", "medium_relevance"})


def apply_keep_for_visualization(df: pd.DataFrame) -> pd.DataFrame:
    """Set keep flag from relevance_label only (scores and labels unchanged)."""
    df = df.copy()
    labels = df["relevance_label"].astype(str)
    df["keep_for_visualization"] = labels.isin(KEEP_LABELS)
    return df


def _is_present(value) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    return bool(str(value).strip())


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    if not INPUT_CLEAN.is_file():
        print(f"Error: input not found: {INPUT_CLEAN}", file=sys.stderr)
        print("Run: python scripts/collect_mediacloud_by_year.py", file=sys.stderr)
        sys.exit(1)

    if not INPUT_AUDIT.is_file():
        print(f"Error: audit not found: {INPUT_AUDIT}", file=sys.stderr)
        print("Run: python scripts/relevance_audit_year_balanced.py", file=sys.stderr)
        sys.exit(1)

    clean = pd.read_csv(INPUT_CLEAN)
    audit = pd.read_csv(INPUT_AUDIT)
    return clean, audit


def merge_datasets(clean: pd.DataFrame, audit: pd.DataFrame) -> pd.DataFrame:
    """Join relevance fields onto clean rows by article_id, then url fallback."""
    audit_unique = audit.drop_duplicates(subset=["article_id"], keep="first")
    merge_cols = ["article_id"] + [c for c in AUDIT_MERGE_COLS if c in audit_unique.columns]

    merged = clean.merge(audit_unique[merge_cols], on="article_id", how="left")

    if "url" in clean.columns and "url" in audit.columns:
        url_audit = audit.drop_duplicates(subset=["url"], keep="first").set_index("url")
        for col in AUDIT_MERGE_COLS:
            if col not in merged.columns:
                continue
            mask = merged[col].isna()
            for idx in merged.index[mask]:
                url = merged.at[idx, "url"]
                if _is_present(url) and url in url_audit.index:
                    merged.at[idx, col] = url_audit.at[url, col]

    master = merged[METADATA_COLS + [c for c in AUDIT_MERGE_COLS if c in merged.columns]].copy()
    for col in PLACEHOLDER_COLS:
        master[col] = pd.NA

    master = apply_keep_for_visualization(master)
    return master[MASTER_COLS]


def print_summary(df: pd.DataFrame) -> None:
    total = len(df)
    print("=" * 60)
    print("MASTER DATASET SUMMARY")
    print("=" * 60)
    print(f"Output: {OUTPUT_CSV}")
    print(f"Total rows: {total}")
    print(f"Column count: {len(df.columns)}")
    print()

    high = int((df["relevance_label"] == "high_relevance").sum())
    medium = int((df["relevance_label"] == "medium_relevance").sum())
    kept = int(df["keep_for_visualization"].fillna(False).astype(bool).sum())
    pct = 100.0 * kept / total if total else 0.0

    print(f"high_relevance:  {high}")
    print(f"medium_relevance: {medium}")
    print(f"keep_for_visualization: {kept} ({pct:.1f}% retained)")
    print("  (True for high_relevance + medium_relevance; False for low + needs_review)")
    print()

    print("Relevance label distribution:")
    if "relevance_label" in df.columns:
        for label, count in df["relevance_label"].value_counts().sort_index().items():
            label_pct = 100.0 * count / total if total else 0.0
            print(f"  {label}: {count} ({label_pct:.1f}%)")
    print()

    print("Year distribution (all rows):")
    if "year" in df.columns:
        for year, count in df["year"].value_counts().sort_index().items():
            year_pct = 100.0 * count / total if total else 0.0
            print(f"  {int(year)}: {count} ({year_pct:.1f}%)")
    print()

    retained = df[df["keep_for_visualization"].fillna(False).astype(bool)]
    print(f"Year distribution (retained rows, n={len(retained)}):")
    if not retained.empty and "year" in retained.columns:
        for year, count in retained["year"].value_counts().sort_index().items():
            year_pct = 100.0 * count / len(retained)
            print(f"  {int(year)}: {count} ({year_pct:.1f}% of retained)")
    print()

    print("Missing value counts (non-null expected columns):")
    for col in df.columns:
        if col in PLACEHOLDER_COLS:
            continue
        missing = int(df[col].isna().sum())
        if missing > 0:
            print(f"  {col}: {missing}")
    if not any(df[c].isna().any() for c in df.columns if c not in PLACEHOLDER_COLS):
        print("  (none — all enrichment columns populated)")
    print()

    print("Placeholder columns (null until topic/frame/sentiment pipelines run):")
    for col in PLACEHOLDER_COLS:
        print(f"  {col}")
    print("=" * 60)


def main() -> None:
    print(f"Reading {INPUT_CLEAN.name}...")
    print(f"Reading {INPUT_AUDIT.name}...\n")
    clean, audit = load_inputs()
    print(f"Clean rows: {len(clean)}  |  Audit rows: {len(audit)}\n")

    master = merge_datasets(clean, audit)

    if len(master) != len(clean):
        print(
            f"Warning: master row count ({len(master)}) != clean ({len(clean)})",
            file=sys.stderr,
        )

    unmatched = master["relevance_score"].isna().sum() if "relevance_score" in master.columns else 0
    if unmatched:
        print(
            f"Warning: {unmatched} rows missing relevance merge — re-run relevance audit.",
            file=sys.stderr,
        )

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    master.to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    print_summary(master)


if __name__ == "__main__":
    main()
