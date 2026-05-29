"""
Broader title-level relevance audit for AI + jobs/work topics (v2).

Reads the clean master dataset (no API calls, no URL scraping).
Scores each article title against expanded AI and work term lists, assigns one of
four relevance labels, exports samples for manual review, and writes a summary
with a data-collection recommendation.

Run from the repository root:
    python scripts/relevance_audit_v2.py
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
OUTPUT_CSV = REPO_ROOT / "data" / "processed" / "relevance_audit_v2.csv"
SUMMARY_TXT = REPO_ROOT / "data" / "processed" / "relevance_audit_v2_summary.txt"

SAMPLE_DIR = REPO_ROOT / "data" / "processed"
SAMPLE_HIGH = SAMPLE_DIR / "sample_high_relevance.csv"
SAMPLE_AI_ONLY = SAMPLE_DIR / "sample_ai_only.csv"
SAMPLE_WORK_ONLY = SAMPLE_DIR / "sample_work_only.csv"
SAMPLE_NEEDS_REVIEW = SAMPLE_DIR / "sample_needs_review.csv"

SAMPLE_SIZE = 100
RANDOM_SEED = 42

# Recommendation thresholds (tune after reviewing v2 output)
STRONG_HIGH_PCT = 30.0
MIN_HIGH_FOR_VIZ = 15.0
MAX_NEEDS_REVIEW_PCT = 45.0
HIGH_WORK_ONLY_PCT = 35.0
MIN_ARTICLES_FOR_VOLUME = 8000

OUTPUT_COLS = [
    "article_id",
    "title",
    "publication_date",
    "source_domain",
    "ai_terms_found",
    "work_terms_found",
    "relevance_label",
]

CATEGORY_ORDER = ["high_relevance", "ai_only", "work_only", "needs_review"]

# ---------------------------------------------------------------------------
# Term lists (user-specified; stored lowercase for matching)
# ---------------------------------------------------------------------------

AI_TERMS: list[str] = [
    "artificial intelligence",
    "generative ai",
    "large language model",
    "machine learning",
    "ai assistant",
    "chatgpt",
    "claude",
    "automation",
    "algorithm",
    "copilot",
    "llm",
    "ai",
]

WORK_TERMS: list[str] = [
    "future of work",
    "knowledge work",
    "white collar",
    "employment",
    "professional",
    "professionals",
    "productivity",
    "workplace",
    "reskilling",
    "upskilling",
    "recruiting",
    "companies",
    "corporate",
    "business",
    "company",
    "workers",
    "worker",
    "careers",
    "career",
    "layoffs",
    "hiring",
    "labour",
    "labor",
    "salary",
    "wages",
    "skills",
    "office",
    "jobs",
    "job",
    "work",
]

# Terms that need word-boundary matching to avoid substring false positives
WORD_BOUNDARY_TERMS: frozenset[str] = frozenset(
    {
        "ai",
        "llm",
        "job",
        "jobs",
        "work",
        "office",
        "company",
        "companies",
        "business",
        "corporate",
        "skills",
        "salary",
        "wages",
        "labor",
        "labour",
        "copilot",
        "claude",
        "worker",
        "workers",
        "career",
        "careers",
        "professional",
        "professionals",
    }
)

AI_TERMS_SORTED = sorted(AI_TERMS, key=len, reverse=True)
WORK_TERMS_SORTED = sorted(WORK_TERMS, key=len, reverse=True)


def _normalize_for_match(text: str) -> str:
    """Lowercase title text for case-insensitive matching."""
    if not text or (isinstance(text, float) and pd.isna(text)):
        return ""
    return str(text).lower()


def _term_matches(text: str, term: str) -> bool:
    """Return True if term appears in text (word boundary when required)."""
    if term in WORD_BOUNDARY_TERMS:
        return bool(re.search(rf"\b{re.escape(term)}\b", text))
    return term in text


def _find_terms(text: str, terms: list[str]) -> list[str]:
    """Return which terms appear in text (each term at most once)."""
    if not text:
        return []

    found: list[str] = []
    for term in terms:
        if _term_matches(text, term):
            found.append(term)
    return found


def analyze_title(
    title: str, normalized_title: str | None = None
) -> tuple[int, int, list[str], list[str]]:
    """Count AI and work terms in the title."""
    text = _normalize_for_match(normalized_title or "")
    if not text:
        text = _normalize_for_match(title)

    ai_found = _find_terms(text, AI_TERMS_SORTED)
    work_found = _find_terms(text, WORK_TERMS_SORTED)
    return len(ai_found), len(work_found), ai_found, work_found


def assign_relevance_label(ai_count: int, work_count: int) -> str:
    if ai_count >= 1 and work_count >= 1:
        return "high_relevance"
    if ai_count >= 1 and work_count == 0:
        return "ai_only"
    if work_count >= 1 and ai_count == 0:
        return "work_only"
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
                "ai_terms_found": ", ".join(ai_found),
                "work_terms_found": ", ".join(work_found),
                "relevance_label": assign_relevance_label(ai_count, work_count),
            }
        )

    return pd.DataFrame(rows)


def _count_terms_from_column(audit: pd.DataFrame, column: str) -> dict[str, int]:
    counter: dict[str, int] = {}
    for terms_str in audit[column].fillna(""):
        for t in str(terms_str).split(", "):
            t = t.strip()
            if t:
                counter[t] = counter.get(t, 0) + 1
    return counter


def category_stats(audit: pd.DataFrame) -> dict[str, tuple[int, float]]:
    total = len(audit)
    stats: dict[str, tuple[int, float]] = {}
    for label in CATEGORY_ORDER:
        count = int((audit["relevance_label"] == label).sum())
        pct = 100.0 * count / total if total else 0.0
        stats[label] = (count, pct)
    return stats


def choose_recommendation(
    total: int,
    stats: dict[str, tuple[int, float]],
) -> str:
    high_pct = stats["high_relevance"][1]
    needs_review_pct = stats["needs_review"][1]
    work_only_pct = stats["work_only"][1]

    if high_pct >= STRONG_HIGH_PCT:
        return "dataset looks strong"

    if high_pct < MIN_HIGH_FOR_VIZ and (
        needs_review_pct > MAX_NEEDS_REVIEW_PCT
        or (work_only_pct >= HIGH_WORK_ONLY_PCT and high_pct < MIN_HIGH_FOR_VIZ)
    ):
        return "dataset needs query refinement"

    if high_pct >= MIN_HIGH_FOR_VIZ and total < MIN_ARTICLES_FOR_VOLUME:
        return "collect more data"

    return "do not collect more data yet"


def export_random_samples(audit: pd.DataFrame) -> dict[str, int]:
    """Write up to 100 random articles per label; return rows written per file."""
    SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
    export_cols = OUTPUT_COLS

    samples = [
        ("high_relevance", SAMPLE_HIGH),
        ("ai_only", SAMPLE_AI_ONLY),
        ("work_only", SAMPLE_WORK_ONLY),
        ("needs_review", SAMPLE_NEEDS_REVIEW),
    ]

    written: dict[str, int] = {}
    for label, path in samples:
        subset = audit[audit["relevance_label"] == label]
        n = min(SAMPLE_SIZE, len(subset))
        if n == 0:
            pd.DataFrame(columns=export_cols).to_csv(path, index=False)
            written[path.name] = 0
            print(f"  {path.name}: 0 rows (no articles in {label})")
            continue
        sample = subset.sample(n=n, random_state=RANDOM_SEED)
        sample[export_cols].to_csv(path, index=False)
        written[path.name] = n
        print(f"  {path.name}: {n} rows")

    return written


def print_summary(audit: pd.DataFrame) -> None:
    """Print counts, percentages, and top matched terms."""
    total = len(audit)
    stats = category_stats(audit)
    ai_counter = _count_terms_from_column(audit, "ai_terms_found")
    work_counter = _count_terms_from_column(audit, "work_terms_found")
    recommendation = choose_recommendation(total, stats)

    print("=" * 60)
    print("RELEVANCE AUDIT V2 SUMMARY")
    print("=" * 60)
    print(f"Total articles: {total}")
    print()

    print("Relevance categories:")
    for label in CATEGORY_ORDER:
        count, pct = stats[label]
        print(f"  {label}: {count} ({pct:.1f}%)")
    print()

    print("Top AI terms (articles containing term in title):")
    for term, count in sorted(ai_counter.items(), key=lambda x: -x[1])[:15]:
        print(f"  {term}: {count}")
    print()

    print("Top work/job terms (articles containing term in title):")
    for term, count in sorted(work_counter.items(), key=lambda x: -x[1])[:15]:
        print(f"  {term}: {count}")
    print()

    print(f"Recommendation: {recommendation}")
    print()
    print("Output files:")
    print(f"  Full audit: {OUTPUT_CSV}")
    print(f"  Summary:    {SUMMARY_TXT}")
    print(f"  Sample high:         {SAMPLE_HIGH}")
    print(f"  Sample ai_only:      {SAMPLE_AI_ONLY}")
    print(f"  Sample work_only:    {SAMPLE_WORK_ONLY}")
    print(f"  Sample needs_review: {SAMPLE_NEEDS_REVIEW}")
    print("=" * 60)


def write_summary(
    audit: pd.DataFrame,
    sample_counts: dict[str, int],
) -> str:
    """Write relevance_audit_v2_summary.txt; return recommendation string."""
    total = len(audit)
    stats = category_stats(audit)
    ai_counter = _count_terms_from_column(audit, "ai_terms_found")
    work_counter = _count_terms_from_column(audit, "work_terms_found")
    recommendation = choose_recommendation(total, stats)

    lines: list[str] = [
        "RELEVANCE AUDIT V2 SUMMARY",
        "=" * 60,
        "",
        f"Input:  {INPUT_CSV.name}",
        f"Output: {OUTPUT_CSV.name}",
        f"Total articles: {total}",
        "",
        "Category counts:",
    ]

    for label in CATEGORY_ORDER:
        count, pct = stats[label]
        lines.append(f"  {label}: {count} ({pct:.1f}%)")

    lines.extend(
        [
            "",
            "Top AI terms (title matches):",
        ]
    )
    for term, count in sorted(ai_counter.items(), key=lambda x: -x[1])[:10]:
        lines.append(f"  {term}: {count}")

    lines.extend(["", "Top work/job terms (title matches):"])
    for term, count in sorted(work_counter.items(), key=lambda x: -x[1])[:10]:
        lines.append(f"  {term}: {count}")

    lines.extend(
        [
            "",
            "Random samples exported:",
        ]
    )
    for name, n in sample_counts.items():
        lines.append(f"  {name}: {n} rows")

    lines.extend(
        [
            "",
            "Note on needs_review:",
            "  Labels are based on title text only. Articles in needs_review may",
            "  still be on-topic if the Media Cloud query matched body/metadata",
            "  but the headline does not repeat the audit lexicon.",
            "",
            f"Recommendation: {recommendation}",
            "",
        ]
    )

    if recommendation == "dataset looks strong":
        lines.append(
            "A large share of titles mention both AI and work/job terms. "
            "The existing dataset is likely sufficient to start visualization."
        )
    elif recommendation == "dataset needs query refinement":
        lines.append(
            "Too few titles show both AI and work signals, or many lack title keywords. "
            "Review sample CSVs and consider tightening or refocusing the Media Cloud query "
            "before collecting more articles."
        )
    elif recommendation == "collect more data":
        lines.append(
            "Title relevance is acceptable but article count is below the volume target. "
            "Consider another collection pass after any query adjustments."
        )
    else:
        lines.append(
            "Manual review of the four sample CSVs is the next step. Prototype visualizations "
            "on the current ~10k articles before expanding Media Cloud collection."
        )

    text = "\n".join(lines) + "\n"
    SUMMARY_TXT.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_TXT.write_text(text, encoding="utf-8")
    return recommendation


def main() -> None:
    if not INPUT_CSV.is_file():
        print(f"Error: input not found: {INPUT_CSV}", file=sys.stderr)
        print("Run: python scripts/prepare_master_dataset.py", file=sys.stderr)
        sys.exit(1)

    print(f"Reading {INPUT_CSV}...\n")
    df = pd.read_csv(INPUT_CSV)
    print(f"Loaded {len(df)} articles.\n")

    print("Scoring titles (expanded AI + work/job lexicon)...")
    audit = build_audit_dataframe(df)

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    audit[OUTPUT_COLS].to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    print("Exporting random samples for manual inspection...")
    sample_counts = export_random_samples(audit)
    print()

    recommendation = write_summary(audit, sample_counts)
    print(f"Wrote {SUMMARY_TXT}")
    print(f"Recommendation: {recommendation}\n")

    print_summary(audit)


if __name__ == "__main__":
    main()
