"""
Analyze relevance score distribution on the visualization corpus (read-only).

Reads visualization_corpus.csv without modifying it. Prints cutoff statistics,
exports random samples at key thresholds, and writes threshold_analysis.txt with
viz-specific threshold recommendations.

Run from the repository root:
    python scripts/analyze_relevance_thresholds.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
INPUT_CSV = REPO_ROOT / "data" / "processed" / "visualization_corpus.csv"
OUTPUT_DIR = REPO_ROOT / "data" / "processed"
REPORT_TXT = OUTPUT_DIR / "threshold_analysis.txt"

DISTRIBUTION_THRESHOLDS = [10, 20, 25, 30, 35, 40, 45, 50]
SAMPLE_THRESHOLDS = [20, 30, 40, 45]
SAMPLE_SIZE = 100
RANDOM_SEED = 42

SAMPLE_COLUMNS = [
    "article_id",
    "title",
    "publication_date",
    "source_domain",
    "year",
    "month",
    "relevance_score",
    "relevance_reason",
    "ai_signals",
    "work_signals",
    "noise_flags",
]

SAMPLE_PATHS = {
    20: OUTPUT_DIR / "sample_score_20.csv",
    30: OUTPUT_DIR / "sample_score_30.csv",
    40: OUTPUT_DIR / "sample_score_40.csv",
    45: OUTPUT_DIR / "sample_score_45.csv",
}


def _top_counts(series: pd.Series, n: int = 10) -> list[tuple[str, int]]:
    counter: dict[str, int] = {}
    for value in series.fillna("").astype(str):
        if not value:
            continue
        for item in value.split(", "):
            item = item.strip()
            if item:
                counter[item] = counter.get(item, 0) + 1
    return sorted(counter.items(), key=lambda x: -x[1])[:n]


def threshold_stats(df: pd.DataFrame, threshold: int, total: int) -> dict:
    """Compute summary stats for articles at or above threshold."""
    subset = df[df["relevance_score"] >= threshold]
    count = len(subset)
    pct = 100.0 * count / total if total else 0.0

    domain_top = subset["source_domain"].fillna("(unknown)").value_counts().head(10)
    ai_top = _top_counts(subset["ai_signals"], n=10)
    work_top = _top_counts(subset["work_signals"], n=10)

    year_counts: dict[str, int] = {}
    if count and "year" in subset.columns:
        for year, n in subset["year"].value_counts().sort_index().items():
            if pd.notna(year):
                year_counts[str(int(year)) if float(year) == int(year) else str(year)] = int(n)

    monthly = pd.Series(dtype=int)
    if count and "month" in subset.columns:
        monthly = subset["month"].fillna("").astype(str)
        monthly = monthly[monthly != ""].value_counts()

    month_stats = ""
    if len(monthly) > 0:
        month_stats = (
            f"months_with_data={len(monthly)}, "
            f"per_month min={monthly.min()}, median={monthly.median():.0f}, max={monthly.max()}"
        )
    else:
        month_stats = "months_with_data=0"

    with_work = int((subset["work_signals"].fillna("").astype(str).str.strip() != "").sum())
    with_ai = int((subset["ai_signals"].fillna("").astype(str).str.strip() != "").sum())
    with_both = int(
        (
            (subset["ai_signals"].fillna("").astype(str).str.strip() != "")
            & (subset["work_signals"].fillna("").astype(str).str.strip() != "")
        ).sum()
    )

    return {
        "threshold": threshold,
        "count": count,
        "pct": pct,
        "domain_top": domain_top,
        "ai_top": ai_top,
        "work_top": work_top,
        "year_counts": year_counts,
        "month_stats": month_stats,
        "with_work": with_work,
        "with_ai": with_ai,
        "with_both": with_both,
    }


def print_distribution_table(df: pd.DataFrame, total: int) -> None:
    print("=" * 60)
    print("RELEVANCE SCORE DISTRIBUTION")
    print("=" * 60)
    print(f"Total articles: {total}")
    print()
    print(f"{'Threshold':<14} {'Count':>8} {'% retained':>12}")
    print("-" * 36)
    for t in DISTRIBUTION_THRESHOLDS:
        count = int((df["relevance_score"] >= t).sum())
        pct = 100.0 * count / total if total else 0.0
        print(f"score >= {t:<5} {count:>8} {pct:>11.1f}%")
    print("=" * 60)
    print()


def export_samples(df: pd.DataFrame) -> dict[int, int]:
    """Export random samples; return rows written per threshold."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    written: dict[int, int] = {}

    for threshold, path in SAMPLE_PATHS.items():
        subset = df[df["relevance_score"] >= threshold]
        n = min(SAMPLE_SIZE, len(subset))
        if n == 0:
            pd.DataFrame(columns=SAMPLE_COLUMNS).to_csv(path, index=False)
            written[threshold] = 0
            print(f"  {path.name}: 0 rows (none >= {threshold})")
            continue
        sample = subset.sample(n=n, random_state=RANDOM_SEED)
        sample[SAMPLE_COLUMNS].to_csv(path, index=False)
        written[threshold] = n
        print(f"  {path.name}: {n} rows (from {len(subset)} >= {threshold})")

    return written


def _format_top_list(items: list[tuple[str, int]] | pd.Series, label: str) -> list[str]:
    lines: list[str] = [f"  {label}:"]
    if isinstance(items, pd.Series):
        if items.empty:
            lines.append("    (none)")
            return lines
        for name, count in items.items():
            lines.append(f"    {name}: {count}")
        return lines

    if not items:
        lines.append("    (none)")
        return lines
    for name, count in items:
        lines.append(f"    {name}: {count}")
    return lines


def write_threshold_report(df: pd.DataFrame, total: int) -> None:
    """Write threshold_analysis.txt with per-cutoff stats and recommendations."""
    lines: list[str] = [
        "RELEVANCE THRESHOLD ANALYSIS",
        "=" * 60,
        "",
        f"Input: {INPUT_CSV.name} (read-only; corpus not modified)",
        f"Total articles scored: {total}",
        "",
        "SCORE DISTRIBUTION (cumulative)",
        "-" * 40,
    ]

    for t in DISTRIBUTION_THRESHOLDS:
        count = int((df["relevance_score"] >= t).sum())
        pct = 100.0 * count / total if total else 0.0
        lines.append(f"  score >= {t}: {count} ({pct:.1f}%)")

    lines.extend(["", "PER-THRESHOLD DETAIL", "=" * 60, ""])

    all_stats = [threshold_stats(df, t, total) for t in DISTRIBUTION_THRESHOLDS]

    for stats in all_stats:
        t = stats["threshold"]
        lines.append(f"--- Threshold: score >= {t} ---")
        lines.append(f"Articles: {stats['count']} ({stats['pct']:.1f}% retained)")
        lines.append(
            f"Signals: ai={stats['with_ai']}, work={stats['with_work']}, both={stats['with_both']}"
        )
        lines.extend(_format_top_list(stats["domain_top"], "Top domains"))
        lines.extend(_format_top_list(stats["ai_top"], "Top AI terms"))
        lines.extend(_format_top_list(stats["work_top"], "Top work terms"))
        if stats["year_counts"]:
            year_str = ", ".join(f"{y}: {n}" for y, n in sorted(stats["year_counts"].items()))
            lines.append(f"  Articles by year: {year_str}")
        else:
            lines.append("  Articles by year: (none)")
        lines.append(f"  Monthly coverage: {stats['month_stats']}")
        lines.append("")

    # Pull key stats for recommendation narrative
    s30 = next(s for s in all_stats if s["threshold"] == 30)
    s35 = next(s for s in all_stats if s["threshold"] == 35)
    s40 = next(s for s in all_stats if s["threshold"] == 40)
    s45 = next(s for s in all_stats if s["threshold"] == 45)

    lines.extend(
        [
            "RECOMMENDATION FOR PLANNED VISUALIZATIONS",
            "=" * 60,
            "",
            "Do not assume the current keep threshold of 45 is optimal. The score",
            "distribution has a long zero-scored tail (median=0) and a cliff between",
            "35 (~14% retained) and 40 (~8% retained).",
            "",
            "1. Coverage Timeline",
            "   Needs: stable monthly counts and continuous time series.",
            f"   At >=30: {s30['count']} articles; at >=35: {s35['count']}; at >=45: {s45['count']}.",
            "   Recommend: score >= 35 (similar volume to >=30, fewer zero-signal rows).",
            "   Avoid >=45 unless the timeline is too sparse at 35 after inspection.",
            "",
            "2. Topic Evolution",
            "   Needs: enough articles per period plus topical diversity.",
            f"   At >=35: {s35['count']} articles with {s35['with_both']} having both AI and work signals.",
            "   Recommend: score >= 35; raise to >=40 if sample_score_30/35 show noisy topics.",
            "",
            "3. Narrative Framing",
            "   Needs: higher precision and interpretable headlines.",
            f"   At >=40: {s40['count']} articles; at >=45: {s45['count']} (modest drop).",
            "   Recommend: score >= 40. Use >=45 only if sample_score_40 still has clear off-topic noise.",
            "",
            "4. Work Language Network",
            "   Needs: non-empty work_signals for co-occurrence edges.",
            f"   At >=35: {s35['with_work']} articles with work signals.",
            f"   At >=45: {s45['with_work']} articles with work signals.",
            "   Recommend: score >= 35 AND work_signals non-empty.",
            "   Optionally require ai_signals for AI×work edges only.",
            "",
            "SUGGESTED GLOBAL THRESHOLD: 35",
            f"  - Retains {s35['count']} articles ({s35['pct']:.1f}%) before the 40-point cliff.",
            f"  - Only {s30['count'] - s35['count']} fewer than >=30; much larger than >=45.",
            "",
            "PER-VIZ OVERRIDES (if not using one global filter):",
            "  - Coverage Timeline + Topic Evolution: >= 35",
            "  - Narrative Framing: >= 40",
            "  - Work Language Network: >= 35 with work_signals present",
            "",
            "HISTORICAL TRENDS CAVEAT:",
            "  Scored articles are heavily concentrated in 2026 regardless of threshold.",
            "  Threshold tuning improves precision and volume but does not rebalance",
            "  2020-2024 coverage; treat early years as thin until collection is adjusted.",
            "",
            "NEXT STEP:",
            "  Review sample_score_20.csv, sample_score_30.csv, sample_score_40.csv,",
            "  and sample_score_45.csv before locking keep_for_visualization or building",
            "  visualization datasets.",
            "",
        ]
    )

    REPORT_TXT.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    if not INPUT_CSV.is_file():
        print(f"Error: input not found: {INPUT_CSV}", file=sys.stderr)
        print("Run: python scripts/build_visualization_corpus.py", file=sys.stderr)
        sys.exit(1)

    print(f"Reading {INPUT_CSV} (read-only)...\n")
    df = pd.read_csv(INPUT_CSV)
    total = len(df)

    print_distribution_table(df, total)

    print("Exporting random samples...")
    export_samples(df)
    print()

    write_threshold_report(df, total)
    print(f"Wrote {REPORT_TXT}")
    print()
    print("Review sample_score_*.csv and threshold_analysis.txt before choosing a cutoff.")


if __name__ == "__main__":
    main()
