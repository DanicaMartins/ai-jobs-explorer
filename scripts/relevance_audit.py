"""
Audit title-level relevance to AI + jobs/work topics.

Reads the clean master dataset (no API calls, no URL scraping).
Scores each article title against AI and work term lists, assigns a relevance label,
and writes outputs for analysis and manual spot-checking.

Run from the repository root:
    python scripts/relevance_audit.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
INPUT_CSV = REPO_ROOT / "data" / "processed" / "mediacloud_clean_combined.csv"
OUTPUT_CSV = REPO_ROOT / "data" / "processed" / "relevance_audit.csv"

SAMPLE_DIR = REPO_ROOT / "data" / "processed"
SAMPLE_HIGH = SAMPLE_DIR / "relevance_audit_sample_high.csv"
SAMPLE_MEDIUM = SAMPLE_DIR / "relevance_audit_sample_medium.csv"
SAMPLE_LOW = SAMPLE_DIR / "relevance_audit_sample_low.csv"

SAMPLE_SIZE = 50
RANDOM_SEED = 42

# ---------------------------------------------------------------------------
# Term lists — longest phrases first so matching prefers full phrases over parts
# ---------------------------------------------------------------------------

AI_TERMS: list[str] = [
    "artificial intelligence",
    "generative ai",
    "machine learning",
    "chatgpt",
    "automation",
    "claude",
    "llm",
    "ai",
]

WORK_TERMS: list[str] = [
    "job market",
    "employment",
    "workplace",
    "productivity",
    "layoffs",
    "workers",
    "hiring",
    "skills",
    "wages",
    "jobs",
]

# Sort by length descending for greedy phrase matching
AI_TERMS_SORTED = sorted(AI_TERMS, key=len, reverse=True)
WORK_TERMS_SORTED = sorted(WORK_TERMS, key=len, reverse=True)


def _normalize_for_match(text: str) -> str:
    """Lowercase title text for case-insensitive matching."""
    if not text or (isinstance(text, float) and pd.isna(text)):
        return ""
    return str(text).lower()


def _find_terms(text: str, terms: list[str]) -> list[str]:
    """
    Return which terms appear in text (each term at most once).
    Multi-word terms use substring match; short tokens use word boundaries.
    """
    if not text:
        return []

    found: list[str] = []
    remaining = text

    for term in terms:
        if term in ("ai", "llm"):
            pattern = rf"\b{re.escape(term)}\b"
            if re.search(pattern, remaining):
                found.append(term)
        else:
            if term in remaining:
                found.append(term)

    return found


def analyze_title(title: str, normalized_title: str | None = None) -> tuple[int, int, list[str], list[str]]:
    """
    Count AI and work terms in the title.
    Uses normalized_title when available (from prepare_master_dataset.py).
    """
    text = _normalize_for_match(normalized_title or "")
    if not text:
        text = _normalize_for_match(title)

    ai_found = _find_terms(text, AI_TERMS_SORTED)
    work_found = _find_terms(text, WORK_TERMS_SORTED)

    return len(ai_found), len(work_found), ai_found, work_found


def assign_relevance_label(ai_count: int, work_count: int) -> str:
    """
    Relevance categories for manual review and downstream filtering.

    high_relevance: at least one AI term and at least one work term (balanced hook)
    medium_relevance: multiple AI terms but only one work term (weaker jobs link)
    low_relevance: AI-only or work-only titles
    needs_review: no terms detected in the title

    medium is checked before high so titles with 2+ AI terms and a single
    work mention are not lumped into the same bucket as simpler dual-topic titles.
    """
    if ai_count == 0 and work_count == 0:
        return "needs_review"
    if ai_count >= 2 and work_count == 1:
        return "medium_relevance"
    if ai_count >= 1 and work_count >= 1:
        return "high_relevance"
    if (ai_count >= 1 and work_count == 0) or (work_count >= 1 and ai_count == 0):
        return "low_relevance"
    return "needs_review"


def build_audit_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Score every row and build the audit output table."""
    rows: list[dict] = []

    for _, row in df.iterrows():
        title = row.get("title", "")
        norm = row.get("normalized_title")
        ai_count, work_count, ai_found, work_found = analyze_title(title, norm)

        rows.append(
            {
                "article_id": row.get("article_id"),
                "title": title,
                "publication_date": row.get("publication_date"),
                "source_domain": row.get("source_domain"),
                "ai_term_count": ai_count,
                "work_term_count": work_count,
                "ai_terms_found": ", ".join(ai_found),
                "work_terms_found": ", ".join(work_found),
                "relevance_label": assign_relevance_label(ai_count, work_count),
            }
        )

    return pd.DataFrame(rows)


def export_random_samples(audit: pd.DataFrame) -> None:
    """Write 50 random articles per label (high / medium / low) for manual inspection."""
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)

    samples = [
        ("high_relevance", SAMPLE_HIGH),
        ("medium_relevance", SAMPLE_MEDIUM),
        ("low_relevance", SAMPLE_LOW),
    ]

    for label, path in samples:
        subset = audit[audit["relevance_label"] == label]
        n = min(SAMPLE_SIZE, len(subset))
        if n == 0:
            pd.DataFrame(columns=audit.columns).to_csv(path, index=False)
            print(f"  {path.name}: 0 rows (no articles in {label})")
            continue
        sample = subset.sample(n=n, random_state=RANDOM_SEED)
        sample.to_csv(path, index=False)
        print(f"  {path.name}: {n} rows")


def print_summary(audit: pd.DataFrame) -> None:
    """Print counts, percentages, and top matched terms."""
    total = len(audit)
    print("=" * 60)
    print("RELEVANCE AUDIT SUMMARY")
    print("=" * 60)
    print(f"Total articles: {total}")
    print()

    print("Relevance categories:")
    for label in ["high_relevance", "medium_relevance", "low_relevance", "needs_review"]:
        count = (audit["relevance_label"] == label).sum()
        pct = 100.0 * count / total if total else 0.0
        print(f"  {label}: {count} ({pct:.1f}%)")
    print()

    # Aggregate term frequencies from comma-separated found columns
    ai_counter: dict[str, int] = {}
    work_counter: dict[str, int] = {}

    for terms_str in audit["ai_terms_found"].fillna(""):
        for t in str(terms_str).split(", "):
            t = t.strip()
            if t:
                ai_counter[t] = ai_counter.get(t, 0) + 1

    for terms_str in audit["work_terms_found"].fillna(""):
        for t in str(terms_str).split(", "):
            t = t.strip()
            if t:
                work_counter[t] = work_counter.get(t, 0) + 1

    print("Top AI terms (articles containing term in title):")
    for term, count in sorted(ai_counter.items(), key=lambda x: -x[1])[:15]:
        print(f"  {term}: {count}")
    print()

    print("Top work terms (articles containing term in title):")
    for term, count in sorted(work_counter.items(), key=lambda x: -x[1])[:15]:
        print(f"  {term}: {count}")
    print()

    print("Output files:")
    print(f"  Full audit: {OUTPUT_CSV}")
    print(f"  Sample high:   {SAMPLE_HIGH}")
    print(f"  Sample medium: {SAMPLE_MEDIUM}")
    print(f"  Sample low:    {SAMPLE_LOW}")
    print("=" * 60)


def main() -> None:
    if not INPUT_CSV.is_file():
        print(f"Error: input not found: {INPUT_CSV}", file=sys.stderr)
        print("Run: python scripts/prepare_master_dataset.py", file=sys.stderr)
        sys.exit(1)

    print(f"Reading {INPUT_CSV}...\n")
    df = pd.read_csv(INPUT_CSV)
    print(f"Loaded {len(df)} articles.\n")

    print("Scoring titles...")
    audit = build_audit_dataframe(df)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    # User-requested columns only in main export (counts used internally; drop for output)
    output_cols = [
        "article_id",
        "title",
        "publication_date",
        "source_domain",
        "ai_terms_found",
        "work_terms_found",
        "relevance_label",
    ]
    audit[output_cols].to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    print("Exporting random samples for manual inspection...")
    export_random_samples(audit)
    print()

    print_summary(audit)


if __name__ == "__main__":
    main()
