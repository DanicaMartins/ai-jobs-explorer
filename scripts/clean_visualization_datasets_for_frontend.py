"""
Light cleanup pass on visualization datasets for frontend consumption.

Reads raw exports from data/visualizations/, applies term merges, noise filters,
and top-N pruning, then writes cleaned copies to data/visualizations/frontend_ready/.

Does not recollect data, call APIs, or modify the master dataset or raw viz files.

Run from the repository root:
    python scripts/clean_visualization_datasets_for_frontend.py
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
INPUT_DIR = REPO_ROOT / "data" / "visualizations"
OUTPUT_DIR = INPUT_DIR / "frontend_ready"

# ---------------------------------------------------------------------------
# Term normalization — merge near-duplicates to canonical labels
# ---------------------------------------------------------------------------

TERM_ALIASES: dict[str, str] = {
    "job": "jobs",
    "worker": "workers",
    "layoff": "layoffs",
    "laid off": "layoffs",
    "lays off": "layoffs",
    "lay off": "layoffs",
    "job cuts": "layoffs",
    "job cut": "layoffs",
    "downsizing": "layoffs",
    "redundancies": "layoffs",
    "hire": "hiring",
    "recruit": "hiring",
    "recruiting": "hiring",
    "recruitment": "hiring",
    "skill": "skills",
    "upskilling": "reskilling",
    "generative": "generative ai",
    "chatgpt": "ChatGPT",
    "openai": "OpenAI",
    "anthropic": "Anthropic",
    "microsoft": "Microsoft",
    "nvidia": "Nvidia",
    "ai": "AI",
}

# Terms too generic to show as chart labels in keyword evolution.
KEYWORD_CHART_BLOCKLIST: frozenset[str] = frozenset(
    {
        "intel",
        "companies",
        "company",
        "business",
        "corporate",
        "work",
        "employee",
        "employees",
        "office",
        "career",
        "careers",
        "talent",
        "staffing",
        "employer",
        "employers",
        "employment",
        "workplace",
        "ibm",
        "amd",
        "aws",
    }
)

# Work-side terms too generic for network edges.
NETWORK_WORK_BLOCKLIST: frozenset[str] = frozenset(
    {
        "work",
        "business",
        "companies",
        "company",
        "corporate",
        "office",
        "employee",
        "employees",
        "talent",
        "staffing",
        "employment",
        "workplace",
        "career",
        "careers",
    }
)

# Narrative frames to keep; everything else rolls into Other.
PRIMARY_FRAMES: list[str] = [
    "Job loss / displacement",
    "AI companies / industry",
    "Skills / reskilling",
    "Hiring / recruiting",
    "Future of work",
]
OTHER_FRAME = "Other"

TOP_KEYWORD_COUNT = 12
TOP_NETWORK_PAIR_COUNT = 24

INTEL_COMPANY_PATTERN = re.compile(r"\bintel\b", re.I)


def normalize_term(term: str) -> str:
    """Map a raw signal term to its canonical chart label."""
    key = term.strip().lower()
    if not key:
        return term
    return TERM_ALIASES.get(key, key)


def split_article_ids(value: object) -> list[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    return [part for part in str(value).split(";") if part]


def join_article_ids(ids: list[str]) -> str:
    return ";".join(dict.fromkeys(ids))


def title_references_intel(title: str) -> bool:
    """True when the headline names Intel the company (not 'intelligence' substring)."""
    return bool(INTEL_COMPANY_PATTERN.search(title or ""))


def is_valid_intel_term(term: str, article_titles: dict[str, str], article_ids: list[str]) -> bool:
    """Drop intel unless at least one linked article title names Intel explicitly."""
    if term.lower() != "intel":
        return True
    return any(title_references_intel(article_titles.get(aid, "")) for aid in article_ids)


def normalize_term_list(terms: list[str]) -> list[str]:
    """Normalize and dedupe a list of terms preserving first-seen order."""
    seen: set[str] = set()
    out: list[str] = []
    for term in terms:
        canon = normalize_term(term)
        key = canon.lower()
        if key not in seen:
            seen.add(key)
            out.append(canon)
    return out


def remap_frame(frame: str) -> str:
    return frame if frame in PRIMARY_FRAMES else OTHER_FRAME


def load_inputs() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, list[dict]]:
    coverage = pd.read_csv(INPUT_DIR / "coverage_timeline.csv")
    keywords = pd.read_csv(INPUT_DIR / "topic_keyword_evolution.csv")
    framing = pd.read_csv(INPUT_DIR / "narrative_framing.csv")
    network = pd.read_csv(INPUT_DIR / "ai_work_language_network.csv")
    with (INPUT_DIR / "article_evidence.json").open(encoding="utf-8") as f:
        evidence = json.load(f)
    return coverage, keywords, framing, network, evidence


def build_title_lookup(evidence: list[dict]) -> dict[str, str]:
    return {str(row["article_id"]): str(row.get("title", "")) for row in evidence}


def clean_coverage(coverage: pd.DataFrame) -> pd.DataFrame:
    """Coverage timeline needs no term changes — pass through sorted."""
    return coverage.sort_values(["year", "month"]).reset_index(drop=True)


def clean_keywords(
    keywords: pd.DataFrame,
    article_titles: dict[str, str],
) -> tuple[pd.DataFrame, list[str]]:
    """
    Merge duplicate terms, drop noisy labels, keep top 12 meaningful keywords.
    """
    groups: dict[tuple[str, int, str, str], set[str]] = defaultdict(set)

    for _, row in keywords.iterrows():
        canon = normalize_term(str(row["keyword"]))
        if canon.lower() in KEYWORD_CHART_BLOCKLIST:
            continue
        ids = split_article_ids(row["article_ids"])
        if not is_valid_intel_term(canon, article_titles, ids):
            continue
        groups[(str(row["month"]), int(row["year"]), canon, str(row["keyword_group"]))].update(ids)

    rebuilt: list[dict] = []
    for (month, year, keyword, keyword_group), ids in groups.items():
        id_list = sorted(ids)
        rebuilt.append(
            {
                "month": month,
                "year": year,
                "keyword": keyword,
                "keyword_group": keyword_group,
                "article_count": len(id_list),
                "article_ids": join_article_ids(id_list),
            }
        )

    merged = pd.DataFrame(rebuilt)
    if merged.empty:
        return merged, []

    totals = merged.groupby("keyword")["article_count"].sum().sort_values(ascending=False)
    kept_keywords = totals.head(TOP_KEYWORD_COUNT).index.tolist()
    cleaned = merged[merged["keyword"].isin(kept_keywords)].copy()
    cleaned = cleaned.sort_values(["year", "month", "keyword_group", "keyword"]).reset_index(drop=True)
    return cleaned, kept_keywords


def clean_framing(framing: pd.DataFrame) -> pd.DataFrame:
    """Keep 5 primary frames + Other; re-aggregate and recompute share_of_month."""
    groups: dict[tuple[str, int, str], set[str]] = defaultdict(set)
    month_totals: dict[tuple[str, int], set[str]] = defaultdict(set)

    for _, row in framing.iterrows():
        month = str(row["month"])
        year = int(row["year"])
        frame = remap_frame(str(row["frame"]))
        ids = split_article_ids(row["article_ids"])
        groups[(month, year, frame)].update(ids)
        month_totals[(month, year)].update(ids)

    rows: list[dict] = []
    frame_order = PRIMARY_FRAMES + [OTHER_FRAME]
    for (month, year, frame), ids in sorted(groups.items(), key=lambda x: (x[0][1], x[0][0], x[0][2])):
        total = len(month_totals[(month, year)])
        id_list = sorted(ids)
        rows.append(
            {
                "month": month,
                "year": year,
                "frame": frame,
                "article_count": len(id_list),
                "share_of_month": round(len(id_list) / total, 4) if total else 0.0,
                "article_ids": join_article_ids(id_list),
            }
        )

    cleaned = pd.DataFrame(rows)
    cleaned["_frame_order"] = cleaned["frame"].map({f: i for i, f in enumerate(frame_order)})
    cleaned = cleaned.sort_values(["year", "month", "_frame_order"]).drop(columns="_frame_order")
    return cleaned.reset_index(drop=True)


def clean_network(
    network: pd.DataFrame,
    article_titles: dict[str, str],
) -> pd.DataFrame:
    """Normalize pairs, drop noise, keep top meaningful edges."""
    pair_years: dict[tuple[str, str, int], list[str]] = defaultdict(list)

    for _, row in network.iterrows():
        ai_term = normalize_term(str(row["ai_term"]))
        work_term = normalize_term(str(row["work_term"]))
        if ai_term.lower() == work_term.lower():
            continue
        if work_term.lower() in NETWORK_WORK_BLOCKLIST:
            continue
        ids = split_article_ids(row["article_ids"])
        if ai_term.lower() == "intel" and not is_valid_intel_term("intel", article_titles, ids):
            continue
        year = int(row["year"])
        for aid in ids:
            pair_years[(ai_term, work_term, year)].append(aid)

    aggregated: list[dict] = []
    global_totals: dict[tuple[str, str], int] = defaultdict(int)

    for (ai_term, work_term, year), ids in pair_years.items():
        unique_ids = list(dict.fromkeys(ids))
        count = len(ids)
        global_totals[(ai_term, work_term)] += count
        aggregated.append(
            {
                "ai_term": ai_term,
                "work_term": work_term,
                "year": year,
                "cooccurrence_count": count,
                "article_count": len(unique_ids),
                "article_ids": join_article_ids(unique_ids),
            }
        )

    if not aggregated:
        return pd.DataFrame(
            columns=[
                "ai_term",
                "work_term",
                "year",
                "cooccurrence_count",
                "article_count",
                "article_ids",
            ]
        )

    top_pairs = {
        pair
        for pair, _ in sorted(global_totals.items(), key=lambda x: -x[1])[:TOP_NETWORK_PAIR_COUNT]
    }

    cleaned = pd.DataFrame(aggregated)
    cleaned = cleaned[cleaned.apply(lambda r: (r["ai_term"], r["work_term"]) in top_pairs, axis=1)]
    cleaned = cleaned.sort_values(["year", "cooccurrence_count"], ascending=[True, False])
    return cleaned.reset_index(drop=True)


def clean_evidence(
    evidence: list[dict],
    kept_keywords: list[str],
) -> list[dict]:
    """Normalize signals, frames, and keywords on each article record."""
    kept_keyword_set = {k.lower() for k in kept_keywords}
    cleaned: list[dict] = []

    for row in evidence:
        ai = normalize_term_list(row.get("ai_signals") or [])
        work = normalize_term_list(row.get("work_signals") or [])
        keywords = normalize_term_list(row.get("keywords") or [])
        keywords = [
            k
            for k in keywords
            if k.lower() in kept_keyword_set or k.lower() not in KEYWORD_CHART_BLOCKLIST
        ]
        keywords = [
            k for k in keywords if k.lower() != "intel" or title_references_intel(row.get("title", ""))
        ]
        chart_keywords = [k for k in keywords if k.lower() in kept_keyword_set]
        if chart_keywords:
            keywords = chart_keywords
        else:
            keywords = [k for k in keywords if k.lower() not in KEYWORD_CHART_BLOCKLIST]

        frames = [remap_frame(f) for f in (row.get("frames") or [])]
        frames = list(dict.fromkeys(frames))

        cleaned.append(
            {
                "article_id": row["article_id"],
                "title": row["title"],
                "url": row["url"],
                "publication_date": row["publication_date"],
                "year": row["year"],
                "month": row["month"],
                "source_name": row["source_name"],
                "source_domain": row["source_domain"],
                "relevance_label": row["relevance_label"],
                "ai_signals": ai,
                "work_signals": work,
                "frames": frames,
                "topic": row.get("topic"),
                "keywords": keywords,
            }
        )

    cleaned.sort(key=lambda r: (r["publication_date"], r["article_id"]))
    return cleaned


def print_summary(
    raw_kw: pd.DataFrame,
    raw_frame: pd.DataFrame,
    raw_net: pd.DataFrame,
    clean_kw: pd.DataFrame,
    clean_frame: pd.DataFrame,
    clean_net: pd.DataFrame,
    kept_keywords: list[str],
) -> None:
    print("=" * 60)
    print("FRONTEND DATASET CLEANUP")
    print("=" * 60)
    print(f"Input:  {INPUT_DIR}")
    print(f"Output: {OUTPUT_DIR}")
    print()

    print("Term merges applied:")
    for src, dst in sorted(TERM_ALIASES.items()):
        if src != dst.lower() and src != dst:
            print(f"  {src} → {dst}")
    print()

    print("Keyword evolution:")
    print(f"  Rows: {len(raw_kw)} → {len(clean_kw)}")
    print(f"  Unique keywords: {raw_kw['keyword'].nunique()} → {clean_kw['keyword'].nunique()}")
    print(f"  Kept top {TOP_KEYWORD_COUNT} terms: {', '.join(kept_keywords)}")
    print()

    print("Narrative framing:")
    print(f"  Rows: {len(raw_frame)} → {len(clean_frame)}")
    print(f"  Frames: {raw_frame['frame'].nunique()} → {clean_frame['frame'].nunique()}")
    print(f"  Primary frames kept: {', '.join(PRIMARY_FRAMES)}")
    print(
        f"  Merged into '{OTHER_FRAME}': Wages / labor market, "
        "Productivity / efficiency, Regulation / policy"
    )
    raw_other = raw_frame[~raw_frame["frame"].isin(PRIMARY_FRAMES)]["article_count"].sum()
    clean_other = clean_frame[clean_frame["frame"] == OTHER_FRAME]["article_count"].sum()
    print(f"  Other frame article hits: {raw_other} raw sparse frames → {clean_other} after merge")
    print()

    print("AI × Work network:")
    print(f"  Rows: {len(raw_net)} → {len(clean_net)}")
    raw_pairs = raw_net.groupby(["ai_term", "work_term"]).ngroups
    clean_pairs = clean_net.groupby(["ai_term", "work_term"]).ngroups if len(clean_net) else 0
    print(f"  Unique pairs (all years): {raw_pairs} → {clean_pairs}")
    if len(clean_net):
        top = (
            clean_net.groupby(["ai_term", "work_term"])["cooccurrence_count"]
            .sum()
            .sort_values(ascending=False)
            .head(8)
        )
        print("  Top cleaned pairs:")
        for (ai, work), count in top.items():
            print(f"    {ai} × {work}: {count}")
    print()

    print("Coverage timeline: copied unchanged")
    print("Article evidence: terms and frames normalized to match cleaned charts")
    print("=" * 60)


def main() -> None:
    required = [
        INPUT_DIR / "coverage_timeline.csv",
        INPUT_DIR / "topic_keyword_evolution.csv",
        INPUT_DIR / "narrative_framing.csv",
        INPUT_DIR / "ai_work_language_network.csv",
        INPUT_DIR / "article_evidence.json",
    ]
    missing = [p for p in required if not p.is_file()]
    if missing:
        print("Error: missing input files:", file=sys.stderr)
        for p in missing:
            print(f"  {p}", file=sys.stderr)
        print("Run: python scripts/create_visualization_datasets.py", file=sys.stderr)
        sys.exit(1)

    coverage, keywords, framing, network, evidence = load_inputs()
    article_titles = build_title_lookup(evidence)

    clean_cov = clean_coverage(coverage)
    clean_kw, kept_keywords = clean_keywords(keywords, article_titles)
    clean_frame = clean_framing(framing)
    clean_net = clean_network(network, article_titles)
    clean_evidence_records = clean_evidence(evidence, kept_keywords)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    clean_cov.to_csv(OUTPUT_DIR / "coverage_timeline.csv", index=False)
    clean_kw.to_csv(OUTPUT_DIR / "topic_keyword_evolution.csv", index=False)
    clean_frame.to_csv(OUTPUT_DIR / "narrative_framing.csv", index=False)
    clean_net.to_csv(OUTPUT_DIR / "ai_work_language_network.csv", index=False)
    with (OUTPUT_DIR / "article_evidence.json").open("w", encoding="utf-8") as f:
        json.dump(clean_evidence_records, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print_summary(keywords, framing, network, clean_kw, clean_frame, clean_net, kept_keywords)


if __name__ == "__main__":
    main()
