"""
Generate visualization-ready datasets from the master analysis file.

Reads only title + metadata from ai_jobs_master_dataset.csv (no API calls,
no scraping). Keeps rows where keep_for_visualization == True and writes five
output files under data/visualizations/.

Run from the repository root:
    python scripts/create_visualization_datasets.py
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

# Allow importing shared lexicons from the sibling scoring script.
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_visualization_corpus import (  # noqa: E402
    AI_COMPANIES_SORTED,
    AI_KEYWORDS_SORTED,
    HIRING_LAYOFF_PATTERNS,
    WORK_KEYWORDS_SORTED,
    WORKFORCE_SORTED,
    _find_pattern_labels,
    _find_terms,
    _normalize_text,
    _term_matches,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
INPUT_CSV = REPO_ROOT / "data" / "processed" / "ai_jobs_master_dataset.csv"
OUTPUT_DIR = REPO_ROOT / "data" / "visualizations"

COVERAGE_OUTPUT = OUTPUT_DIR / "coverage_timeline.csv"
KEYWORD_OUTPUT = OUTPUT_DIR / "topic_keyword_evolution.csv"
FRAMING_OUTPUT = OUTPUT_DIR / "narrative_framing.csv"
NETWORK_OUTPUT = OUTPUT_DIR / "ai_work_language_network.csv"
EVIDENCE_OUTPUT = OUTPUT_DIR / "article_evidence.json"

# ---------------------------------------------------------------------------
# Curated keywords for Topic / Keyword Evolution (longest phrases first)
# Each entry: (display label, match term or None to use regex below)
# ---------------------------------------------------------------------------

CURATED_KEYWORD_SPECS: list[tuple[str, str | None]] = [
    ("generative AI", "generative ai"),
    ("artificial intelligence", "artificial intelligence"),
    ("ChatGPT", "chatgpt"),
    ("OpenAI", "openai"),
    ("Anthropic", "anthropic"),
    ("Microsoft", "microsoft"),
    ("Nvidia", "nvidia"),
    ("automation", "automation"),
    ("productivity", "productivity"),
    ("reskilling", "reskilling"),
    ("workforce", "workforce"),
    ("workers", "workers"),
    ("layoffs", None),  # matched via HIRING_LAYOFF_PATTERNS
    ("hiring", None),
    ("skills", "skills"),
    ("jobs", "jobs"),
    ("AI", "ai"),
]

# ---------------------------------------------------------------------------
# Narrative framing rules — transparent keyword / phrase matching
# An article can match multiple frames (multi-label).
# ---------------------------------------------------------------------------

@dataclass
class FrameRule:
    """One narrative frame with human-readable label and match patterns."""

    label: str
    phrases: list[str] = field(default_factory=list)
    patterns: list[re.Pattern[str]] = field(default_factory=list)


def _compile_frame_rules() -> list[FrameRule]:
    """Build the eight rule-based narrative frames from the plan."""
    return [
        FrameRule(
            label="Job loss / displacement",
            phrases=[
                "job loss",
                "job cuts",
                "laid off",
                "lay off",
                "lays off",
                "downsizing",
                "displacement",
                "unemployment",
            ],
            patterns=[
                re.compile(r"\blayoffs?\b"),
                re.compile(r"\bredundan(?:cy|cies)\b"),
                re.compile(r"\brif\b"),
                re.compile(r"\breplace(?:d|s|ment)?\b"),
                re.compile(r"\beliminate(?:d|s)?\b"),
                re.compile(r"\bdestroy(?:s|ed|ing)?\b"),
                re.compile(r"\blose(?:s|ing)?\b.*\bjobs?\b"),
                re.compile(r"\btake(?:s|n)?\b.*\bjobs?\b"),
            ],
        ),
        FrameRule(
            label="Productivity / efficiency",
            phrases=[
                "productivity",
                "efficiency",
                "efficient",
                "output",
                "augment",
                "automate",
                "streamline",
                "save time",
                "do more with less",
            ],
        ),
        FrameRule(
            label="Hiring / recruiting",
            phrases=[
                "hiring",
                "recruit",
                "recruitment",
                "recruiting",
                "talent",
                "headcount",
                "h-1b",
                "h1b",
                "job growth",
                "job creation",
                "open roles",
            ],
        ),
        FrameRule(
            label="Skills / reskilling",
            phrases=[
                "skills",
                "reskilling",
                "upskilling",
                "retrain",
                "retraining",
                "training",
                "education",
                "workforce development",
            ],
            patterns=[re.compile(r"\blearn(?:ing|s)?\b")],
        ),
        FrameRule(
            label="Future of work",
            phrases=[
                "future of work",
                "future of jobs",
                "workplace",
                "remote work",
                "hybrid work",
                "return to office",
                "knowledge work",
                "white collar",
            ],
        ),
        FrameRule(
            label="AI companies / industry",
            phrases=list(AI_COMPANIES_SORTED)
            + ["openai", "anthropic", "nvidia", "microsoft", "deepmind", "earnings", "capex", "chip"],
        ),
        FrameRule(
            label="Regulation / policy",
            phrases=[
                "regulation",
                "regulate",
                "policy",
                "lawmakers",
                "congress",
                "senate",
                "executive order",
                "ban",
                "oversight",
                "eu ai act",
                "compliance",
            ],
            patterns=[re.compile(r"\blaw(?:s|makers?)?\b")],
        ),
        FrameRule(
            label="Wages / labor market",
            phrases=[
                "wages",
                "wage",
                "salary",
                "compensation",
                "labor market",
                "labour market",
                "union",
                "strike",
                "bargaining",
                "income",
            ],
            patterns=[re.compile(r"\bpay(?:s|ing|roll)?\b")],
        ),
    ]


FRAME_RULES = _compile_frame_rules()

# Hiring/layoff labels we reuse for curated keyword matching.
LAYOFF_LABELS = frozenset({"layoffs", "laid off", "lays off", "lay off", "job cuts", "job cut"})
HIRING_LABELS = frozenset({"hiring", "recruit"})


@dataclass
class ArticleEnrichment:
    """Precomputed signals for one article — reused across all five outputs."""

    article_id: str
    title: str
    url: str
    publication_date: str
    year: int
    month: str
    source_name: str
    source_domain: str
    relevance_label: str
    topic: str | None
    ai_signals: list[str]
    work_signals: list[str]
    title_text: str
    combined_text: str
    ai_terms: set[str]
    work_terms: set[str]
    curated_keywords: set[str]
    keyword_entries: list[tuple[str, str]]  # (keyword, keyword_group)
    frames: list[str]
    keywords_union: list[str]


def parse_signal_list(value: object) -> list[str]:
    """Turn a comma-separated signal column into a clean lowercase list."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    text = str(value).strip()
    if not text:
        return []
    return [part.strip().lower() for part in text.split(",") if part.strip()]


def join_article_ids(ids: list[str]) -> str:
    """Join article IDs with semicolons for safe CSV storage."""
    return ";".join(ids)


def _is_truthy_keep(value: object) -> bool:
    """Parse keep_for_visualization from CSV (True/False strings or booleans)."""
    if isinstance(value, bool):
        return value
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    return str(value).strip().lower() in {"true", "1", "yes"}


def _match_curated_keywords(title_text: str) -> set[str]:
    """Find curated track-list keywords in the article title."""
    found: set[str] = set()
    for label, match_term in CURATED_KEYWORD_SPECS:
        if match_term is None:
            if label == "layoffs":
                if any(
                    pattern.search(title_text)
                    for pat_label, pattern in HIRING_LAYOFF_PATTERNS
                    if pat_label in LAYOFF_LABELS
                ):
                    found.add(label)
            elif label == "hiring":
                if any(
                    pattern.search(title_text)
                    for pat_label, pattern in HIRING_LAYOFF_PATTERNS
                    if pat_label in HIRING_LABELS
                ):
                    found.add(label)
            continue
        if _term_matches(title_text, match_term):
            found.add(label)
    return found


def _match_frames(text: str) -> list[str]:
    """Return all narrative frames that match the combined article text."""
    matched: list[str] = []
    for rule in FRAME_RULES:
        hit = False
        for phrase in rule.phrases:
            if phrase in text or _term_matches(text, phrase):
                hit = True
                break
        if not hit:
            for pattern in rule.patterns:
                if pattern.search(text):
                    hit = True
                    break
        if hit:
            matched.append(rule.label)
    return matched


def _extract_ai_terms(title_text: str, ai_signals: list[str]) -> set[str]:
    """Collect unique AI terms from title scan + stored ai_signals."""
    scanned = _find_terms(title_text, AI_KEYWORDS_SORTED) + _find_terms(
        title_text, AI_COMPANIES_SORTED
    )
    return set(scanned) | set(ai_signals)


def _extract_work_terms(title_text: str, work_signals: list[str]) -> set[str]:
    """Collect unique work terms from title scan + stored work_signals."""
    scanned = (
        _find_terms(title_text, WORK_KEYWORDS_SORTED)
        + _find_terms(title_text, WORKFORCE_SORTED)
        + _find_pattern_labels(title_text, HIRING_LAYOFF_PATTERNS)
    )
    return set(scanned) | set(work_signals)


def _build_keyword_entries(
    ai_signals: list[str],
    work_signals: list[str],
    curated_keywords: set[str],
) -> list[tuple[str, str]]:
    """
    Build (keyword, keyword_group) pairs for one article.

    Signal terms take priority over curated matches with the same normalized key.
    """
    entries: dict[tuple[str, str], None] = {}

    for term in ai_signals:
        entries[(term, "ai_signal")] = None

    for term in work_signals:
        entries[(term, "work_signal")] = None

    # Track which normalized keys already have a signal-group assignment.
    signal_keys = {term for term, _ in entries}

    for label in curated_keywords:
        norm = label.lower()
        if norm in signal_keys:
            continue
        entries[(label, "curated")] = None

    return sorted(entries.keys(), key=lambda x: (x[1], x[0]))


def enrich_article(row: pd.Series) -> ArticleEnrichment:
    """Compute all derived fields for one retained article row."""
    ai_signals = parse_signal_list(row.get("ai_signals"))
    work_signals = parse_signal_list(row.get("work_signals"))
    title_text = _normalize_text(row.get("normalized_title"), row.get("title"))
    combined_text = _normalize_text(
        row.get("title"),
        row.get("normalized_title"),
        row.get("ai_signals"),
        row.get("work_signals"),
    )

    curated = _match_curated_keywords(title_text)
    ai_terms = _extract_ai_terms(title_text, ai_signals)
    work_terms = _extract_work_terms(title_text, work_signals)
    frames = _match_frames(combined_text)
    keyword_entries = _build_keyword_entries(ai_signals, work_signals, curated)

    topic_val = row.get("topic")
    topic: str | None = None
    if topic_val is not None and not (isinstance(topic_val, float) and pd.isna(topic_val)):
        topic_str = str(topic_val).strip()
        if topic_str:
            topic = topic_str

    keyword_set = {kw for kw, _ in keyword_entries}
    keywords_union = sorted(keyword_set)

    return ArticleEnrichment(
        article_id=str(row["article_id"]),
        title=str(row.get("title", "")),
        url=str(row.get("url", "")),
        publication_date=str(row.get("publication_date", "")),
        year=int(row["year"]),
        month=str(row["month"]),
        source_name=str(row.get("source_name", "")),
        source_domain=str(row.get("source_domain", "")),
        relevance_label=str(row.get("relevance_label", "")),
        topic=topic,
        ai_signals=ai_signals,
        work_signals=work_signals,
        title_text=title_text,
        combined_text=combined_text,
        ai_terms=ai_terms,
        work_terms=work_terms,
        curated_keywords=curated,
        keyword_entries=keyword_entries,
        frames=frames,
        keywords_union=keywords_union,
    )


# ---------------------------------------------------------------------------
# 1. Coverage Timeline — monthly article volume
# ---------------------------------------------------------------------------


def build_coverage_timeline(enrichments: list[ArticleEnrichment]) -> pd.DataFrame:
    """Aggregate article counts by month and year."""
    groups: dict[tuple[str, int], list[str]] = defaultdict(list)
    for art in enrichments:
        groups[(art.month, art.year)].append(art.article_id)

    rows = [
        {
            "month": month,
            "year": year,
            "article_count": len(ids),
            "article_ids": join_article_ids(ids),
        }
        for (month, year), ids in sorted(groups.items(), key=lambda x: (x[0][1], x[0][0]))
    ]
    return pd.DataFrame(rows, columns=["month", "year", "article_count", "article_ids"])


# ---------------------------------------------------------------------------
# 2. Topic / Keyword Evolution — signal + curated keywords over time
# ---------------------------------------------------------------------------


def build_topic_keyword_evolution(enrichments: list[ArticleEnrichment]) -> pd.DataFrame:
    """Count articles per (month, year, keyword, keyword_group)."""
    groups: dict[tuple[str, int, str, str], list[str]] = defaultdict(list)
    for art in enrichments:
        for keyword, keyword_group in art.keyword_entries:
            groups[(art.month, art.year, keyword, keyword_group)].append(art.article_id)

    rows = [
        {
            "month": month,
            "year": year,
            "keyword": keyword,
            "keyword_group": keyword_group,
            "article_count": len(ids),
            "article_ids": join_article_ids(ids),
        }
        for (month, year, keyword, keyword_group), ids in sorted(
            groups.items(), key=lambda x: (x[0][1], x[0][0], x[0][3], x[0][2])
        )
    ]
    return pd.DataFrame(
        rows,
        columns=["month", "year", "keyword", "keyword_group", "article_count", "article_ids"],
    )


# ---------------------------------------------------------------------------
# 3. Narrative Framing Explorer — rule-based frames by month
# ---------------------------------------------------------------------------


def build_narrative_framing(enrichments: list[ArticleEnrichment]) -> pd.DataFrame:
    """Count frame matches per month; share_of_month = frame count / month total."""
    month_totals: dict[tuple[str, int], int] = defaultdict(int)
    for art in enrichments:
        month_totals[(art.month, art.year)] += 1

    groups: dict[tuple[str, int, str], list[str]] = defaultdict(list)
    for art in enrichments:
        for frame in art.frames:
            groups[(art.month, art.year, frame)].append(art.article_id)

    rows = []
    for (month, year, frame), ids in sorted(groups.items(), key=lambda x: (x[0][1], x[0][0], x[0][2])):
        total = month_totals[(month, year)]
        share = round(len(ids) / total, 4) if total else 0.0
        rows.append(
            {
                "month": month,
                "year": year,
                "frame": frame,
                "article_count": len(ids),
                "share_of_month": share,
                "article_ids": join_article_ids(ids),
            }
        )

    return pd.DataFrame(
        rows,
        columns=["month", "year", "frame", "article_count", "share_of_month", "article_ids"],
    )


# ---------------------------------------------------------------------------
# 4. AI × Work Language Network — co-occurring term pairs by year
# ---------------------------------------------------------------------------


def build_language_network(enrichments: list[ArticleEnrichment]) -> pd.DataFrame:
    """
    For each article with both AI and work terms, emit all pairs.
    Aggregate cooccurrence_count (pair instances) and article_count (unique articles).
    """
    pair_instances: dict[tuple[str, str, int], list[str]] = defaultdict(list)

    for art in enrichments:
        if not art.ai_terms or not art.work_terms:
            continue
        for ai_term in sorted(art.ai_terms):
            for work_term in sorted(art.work_terms):
                if ai_term == work_term:
                    continue
                pair_instances[(ai_term, work_term, art.year)].append(art.article_id)

    rows = []
    for (ai_term, work_term, year), id_list in pair_instances.items():
        rows.append(
            {
                "ai_term": ai_term,
                "work_term": work_term,
                "year": year,
                "cooccurrence_count": len(id_list),
                "article_count": len(set(id_list)),
                "article_ids": join_article_ids(list(dict.fromkeys(id_list))),
            }
        )

    rows.sort(key=lambda r: (r["year"], -r["cooccurrence_count"], r["ai_term"], r["work_term"]))
    return pd.DataFrame(
        rows,
        columns=[
            "ai_term",
            "work_term",
            "year",
            "cooccurrence_count",
            "article_count",
            "article_ids",
        ],
    )


# ---------------------------------------------------------------------------
# 5. Article Evidence Panel — one JSON record per retained article
# ---------------------------------------------------------------------------


def build_article_evidence(enrichments: list[ArticleEnrichment]) -> list[dict]:
    """Build the evidence panel payload sorted by publication date."""
    records = [
        {
            "article_id": art.article_id,
            "title": art.title,
            "url": art.url,
            "publication_date": art.publication_date,
            "year": art.year,
            "month": art.month,
            "source_name": art.source_name,
            "source_domain": art.source_domain,
            "relevance_label": art.relevance_label,
            "ai_signals": art.ai_signals,
            "work_signals": art.work_signals,
            "frames": art.frames,
            "topic": art.topic,
            "keywords": art.keywords_union,
        }
        for art in enrichments
    ]
    records.sort(key=lambda r: (r["publication_date"], r["article_id"]))
    return records


# ---------------------------------------------------------------------------
# Summary helpers
# ---------------------------------------------------------------------------


def _top_keyword_counts(keyword_df: pd.DataFrame, n: int = 15) -> list[tuple[str, int]]:
    totals: dict[str, int] = defaultdict(int)
    for _, row in keyword_df.iterrows():
        totals[str(row["keyword"])] += int(row["article_count"])
    return sorted(totals.items(), key=lambda x: -x[1])[:n]


def _top_frame_counts(framing_df: pd.DataFrame, n: int = 10) -> list[tuple[str, int]]:
    totals: dict[str, int] = defaultdict(int)
    for _, row in framing_df.iterrows():
        totals[str(row["frame"])] += int(row["article_count"])
    return sorted(totals.items(), key=lambda x: -x[1])[:n]


def _top_network_pairs(network_df: pd.DataFrame, n: int = 15) -> list[tuple[str, int]]:
    totals: dict[str, int] = defaultdict(int)
    for _, row in network_df.iterrows():
        label = f"{row['ai_term']} × {row['work_term']}"
        totals[label] += int(row["cooccurrence_count"])
    return sorted(totals.items(), key=lambda x: -x[1])[:n]


def print_summary(
    enrichments: list[ArticleEnrichment],
    coverage_df: pd.DataFrame,
    keyword_df: pd.DataFrame,
    framing_df: pd.DataFrame,
    network_df: pd.DataFrame,
    evidence: list[dict],
) -> None:
    """Print a human-readable pipeline summary to stdout."""
    dates = [art.publication_date for art in enrichments if art.publication_date]
    date_start = min(dates) if dates else "n/a"
    date_end = max(dates) if dates else "n/a"

    print("=" * 60)
    print("VISUALIZATION DATASET GENERATION")
    print("=" * 60)
    print(f"Total retained articles used: {len(enrichments)}")
    print(f"Date range: {date_start} → {date_end}")
    print()
    print(f"Monthly rows created:        {len(coverage_df)}")
    print(f"Keyword rows created:        {len(keyword_df)}")
    print(f"Framing rows created:        {len(framing_df)}")
    print(f"Network edges created:       {len(network_df)}")
    print(f"Articles in evidence JSON:   {len(evidence)}")
    print()

    print("Top frames (by total article_count across months):")
    for frame, count in _top_frame_counts(framing_df, n=10):
        print(f"  {frame}: {count}")
    print()

    print("Top keywords (by total article_count):")
    for keyword, count in _top_keyword_counts(keyword_df, n=15):
        print(f"  {keyword}: {count}")
    print()

    print("Top AI × work network pairs (by cooccurrence_count, all years):")
    for pair, count in _top_network_pairs(network_df, n=15):
        print(f"  {pair}: {count}")
    print()

    print("Output files:")
    for path in [COVERAGE_OUTPUT, KEYWORD_OUTPUT, FRAMING_OUTPUT, NETWORK_OUTPUT, EVIDENCE_OUTPUT]:
        print(f"  {path}")
    print("=" * 60)


def main() -> None:
    if not INPUT_CSV.is_file():
        print(f"Error: input not found: {INPUT_CSV}", file=sys.stderr)
        print("Run: python scripts/build_master_dataset.py", file=sys.stderr)
        sys.exit(1)

    print(f"Reading {INPUT_CSV}...")
    df = pd.read_csv(INPUT_CSV)
    retained = df[df["keep_for_visualization"].apply(_is_truthy_keep)].copy()
    enrichments = [enrich_article(row) for _, row in retained.iterrows()]
    print(f"Retained {len(enrichments)} of {len(df)} articles\n")

    coverage_df = build_coverage_timeline(enrichments)
    keyword_df = build_topic_keyword_evolution(enrichments)
    framing_df = build_narrative_framing(enrichments)
    network_df = build_language_network(enrichments)
    evidence = build_article_evidence(enrichments)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    coverage_df.to_csv(COVERAGE_OUTPUT, index=False)
    keyword_df.to_csv(KEYWORD_OUTPUT, index=False)
    framing_df.to_csv(FRAMING_OUTPUT, index=False)
    network_df.to_csv(NETWORK_OUTPUT, index=False)
    with EVIDENCE_OUTPUT.open("w", encoding="utf-8") as f:
        json.dump(evidence, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print_summary(enrichments, coverage_df, keyword_df, framing_df, network_df, evidence)


if __name__ == "__main__":
    main()
