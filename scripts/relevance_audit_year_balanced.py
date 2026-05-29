"""
Relevance scoring audit for the year-balanced historical corpus.

Runs the same scoring logic as build_visualization_corpus.py on
mediacloud_year_balanced_clean.csv (no API calls). Assigns review categories,
exports samples, and prints summary stats including year distribution.

Run from the repository root:
    python scripts/relevance_audit_year_balanced.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

# Allow imports when run as: python scripts/relevance_audit_year_balanced.py
_SCRIPTS_DIR = Path(__file__).resolve().parent
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from build_visualization_corpus import (  # noqa: E402
    KEEP_SCORE_THRESHOLD,
    _top_counts,
    score_dataframe,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
INPUT_CSV = REPO_ROOT / "data" / "processed" / "mediacloud_year_balanced_clean.csv"
OUTPUT_CSV = REPO_ROOT / "data" / "processed" / "relevance_audit_year_balanced.csv"

SAMPLE_DIR = REPO_ROOT / "data" / "processed"
SAMPLE_HIGH = SAMPLE_DIR / "sample_high_relevance.csv"
SAMPLE_MEDIUM = SAMPLE_DIR / "sample_medium_relevance.csv"
SAMPLE_LOW = SAMPLE_DIR / "sample_low_relevance.csv"
SAMPLE_NEEDS_REVIEW = SAMPLE_DIR / "sample_needs_review.csv"

SAMPLE_SIZE = 100
RANDOM_SEED = 42

CATEGORY_ORDER = [
    "high_relevance",
    "medium_relevance",
    "low_relevance",
    "needs_review",
]

AUDIT_OUTPUT_COLS = [
    "article_id",
    "title",
    "publication_date",
    "source_domain",
    "year",
    "collection_year_bucket",
    "relevance_score",
    "relevance_reason",
    "keep_for_visualization",
    "ai_signals",
    "work_signals",
    "noise_flags",
    "relevance_label",
]

SAMPLE_COLS = [
    "article_id",
    "title",
    "publication_date",
    "source_domain",
    "year",
    "collection_year_bucket",
    "relevance_score",
    "relevance_reason",
    "ai_signals",
    "work_signals",
    "noise_flags",
    "relevance_label",
]


def _has_signals(value: object) -> bool:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    return bool(str(value).strip())


def assign_relevance_label(row: pd.Series) -> str:
    """
    Map pipeline scores + signals to audit categories for manual review.

    high_relevance: passes keep_for_visualization (score + noise rules)
    medium_relevance: score >= 35 with signals but below keep threshold
    low_relevance: weak signal (score 10–34) with some AI/work match
    needs_review: no signals or score < 10
    """
    score = int(row.get("relevance_score") or 0)
    has_ai = _has_signals(row.get("ai_signals"))
    has_work = _has_signals(row.get("work_signals"))
    keep = bool(row.get("keep_for_visualization"))

    if not has_ai and not has_work:
        return "needs_review"
    if keep:
        return "high_relevance"
    if score >= 35:
        return "medium_relevance"
    if score >= 10:
        return "low_relevance"
    return "needs_review"


def build_audit(df: pd.DataFrame) -> pd.DataFrame:
    scored = score_dataframe(df)
    scored["collection_year_bucket"] = df["collection_year_bucket"].values
    scored["relevance_label"] = scored.apply(assign_relevance_label, axis=1)
    return scored


def export_samples(audit: pd.DataFrame) -> None:
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    samples = [
        ("high_relevance", SAMPLE_HIGH),
        ("medium_relevance", SAMPLE_MEDIUM),
        ("low_relevance", SAMPLE_LOW),
        ("needs_review", SAMPLE_NEEDS_REVIEW),
    ]
    for label, path in samples:
        subset = audit[audit["relevance_label"] == label]
        n = min(SAMPLE_SIZE, len(subset))
        if n == 0:
            pd.DataFrame(columns=SAMPLE_COLS).to_csv(path, index=False)
            print(f"  {path.name}: 0 rows")
            continue
        subset.sample(n=n, random_state=RANDOM_SEED)[SAMPLE_COLS].to_csv(path, index=False)
        print(f"  {path.name}: {n} rows (from {len(subset)} in {label})")


def print_year_distribution(audit: pd.DataFrame, label: str) -> None:
    subset = audit[audit["relevance_label"] == label]
    if subset.empty:
        print("    (none)")
        return
    counts = subset["year"].value_counts().sort_index()
    for year, count in counts.items():
        pct = 100.0 * count / len(subset)
        print(f"    {int(year)}: {count} ({pct:.1f}% of category)")


def print_summary(audit: pd.DataFrame) -> None:
    total = len(audit)
    print("=" * 60)
    print("YEAR-BALANCED RELEVANCE AUDIT")
    print("=" * 60)
    print(f"Input:  {INPUT_CSV.name}")
    print(f"Output: {OUTPUT_CSV.name}")
    print(f"Total articles: {total}")
    print(f"Keep threshold (high): score >= {KEEP_SCORE_THRESHOLD} + noise rules")
    print()

    print("Category counts:")
    for label in CATEGORY_ORDER:
        count = int((audit["relevance_label"] == label).sum())
        pct = 100.0 * count / total if total else 0.0
        print(f"  {label}: {count} ({pct:.1f}%)")
    print()

    print("Year distribution within each category:")
    for label in CATEGORY_ORDER:
        print(f"  {label}:")
        print_year_distribution(audit, label)
    print()

    print("Top AI terms (keywords + companies in titles):")
    for term, count in _top_counts(audit["ai_signals"], n=15):
        print(f"  {term}: {count}")
    print()

    print("Top work/job terms (titles):")
    for term, count in _top_counts(audit["work_signals"], n=15):
        print(f"  {term}: {count}")
    print()

    kept = int(audit["keep_for_visualization"].sum())
    print(f"Articles passing keep_for_visualization: {kept} ({100.0 * kept / total:.1f}%)")
    print()
    print("Sample files:")
    print(f"  {SAMPLE_HIGH.name}")
    print(f"  {SAMPLE_MEDIUM.name}")
    print(f"  {SAMPLE_LOW.name}")
    print(f"  {SAMPLE_NEEDS_REVIEW.name}")
    print("=" * 60)


def main() -> None:
    if not INPUT_CSV.is_file():
        print(f"Error: input not found: {INPUT_CSV}", file=sys.stderr)
        print("Run: python scripts/collect_mediacloud_by_year.py", file=sys.stderr)
        sys.exit(1)

    print(f"Reading {INPUT_CSV}...\n")
    df = pd.read_csv(INPUT_CSV)
    print(f"Loaded {len(df)} articles.\n")

    print("Scoring (same pipeline as build_visualization_corpus.py)...")
    audit = build_audit(df)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    audit[AUDIT_OUTPUT_COLS].to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    print("Exporting random samples...")
    export_samples(audit)
    print()

    print_summary(audit)


if __name__ == "__main__":
    main()
