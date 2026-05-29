"""
Relevance-scoring pipeline for the visualization corpus.

Scores every article in the clean master dataset using title text (and optional
snippet), applies noise-category penalties, and writes a filtered corpus for viz.

For historical 2020–2026 work, prefer mediacloud_year_balanced_clean.csv
(collect_mediacloud_by_year.py). This script defaults to mediacloud_clean_combined.csv
(Stage 3/4 recent-news slice).

Run from the repository root:
    python scripts/build_visualization_corpus.py
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
INPUT_CSV = REPO_ROOT / "data" / "processed" / "mediacloud_clean_combined.csv"
OUTPUT_CSV = REPO_ROOT / "data" / "processed" / "visualization_corpus.csv"

KEEP_SCORE_THRESHOLD = 45

# ---------------------------------------------------------------------------
# Signal lexicons (longest phrases first within each group)
# ---------------------------------------------------------------------------

AI_KEYWORDS: list[str] = [
    "artificial intelligence",
    "large language model",
    "generative ai",
    "machine learning",
    "deep learning",
    "neural network",
    "computer vision",
    "natural language processing",
    "ai assistant",
    "chatgpt",
    "automation",
    "algorithm",
    "agentic",
    "robotics",
    "chatbot",
    "copilot",
    "generative",
    "claude",
    "llm",
    "gpt",
    "ai",
]

AI_COMPANIES: list[str] = [
    "openai",
    "anthropic",
    "deepmind",
    "google deepmind",
    "nvidia",
    "microsoft",
    "meta platforms",
    "meta ai",
    "alphabet",
    "amazon web services",
    "aws",
    "google cloud",
    "ibm",
    "intel",
    "amd",
    "hugging face",
    "stability ai",
    "mistral",
    "cohere",
    "databricks",
    "palantir",
    "servicenow",
    "salesforce",
    "workday",
    "perplexity",
    "xai",
    "scale ai",
    "c3.ai",
    "apple intelligence",
    "gemini",
]

WORK_KEYWORDS: list[str] = [
    "future of work",
    "knowledge work",
    "white collar",
    "job market",
    "employment",
    "workforce",
    "workplace",
    "productivity",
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
    "salary",
    "wages",
    "skills",
    "office",
    "jobs",
    "job",
    "work",
]

WORKFORCE_PHRASES: list[str] = [
    "return to office",
    "remote work",
    "hybrid work",
    "gig economy",
    "labor market",
    "labour market",
    "labor force",
    "labour force",
    "human resources",
    "talent pipeline",
    "employee",
    "employees",
    "employer",
    "employers",
    "staffing",
    "headcount",
    "personnel",
    "workforce",
    "furlough",
    "union",
    "staff",
    "talent",
]

# Regex patterns for hiring / layoff language (matched once each)
HIRING_LAYOFF_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("layoffs", re.compile(r"\blayoffs?\b")),
    ("laid off", re.compile(r"\blaid\s+off\b")),
    ("lays off", re.compile(r"\blays\s+off\b")),
    ("lay off", re.compile(r"\blay\s+off\b")),
    ("job cuts", re.compile(r"\bjob\s+cuts?\b")),
    ("job cut", re.compile(r"\bjob\s+cut\b")),
    ("hiring freeze", re.compile(r"\bhiring\s+freeze\b")),
    ("freeze hiring", re.compile(r"\bfreeze\s+hiring\b")),
    ("downsizing", re.compile(r"\bdownsizing\b")),
    ("redundancies", re.compile(r"\bredundan(?:cy|cies)\b")),
    ("workforce reduction", re.compile(r"\bworkforce\s+reduction\b")),
    ("rif", re.compile(r"\brif\b")),
    ("h-1b", re.compile(r"\bh-?1b\b")),
    ("hiring", re.compile(r"\bhiring\b")),
    ("recruit", re.compile(r"\brecruit(?:ing|ment)?\b")),
    ("let go", re.compile(r"\blet\s+go\b")),
]

WORD_BOUNDARY_TERMS: frozenset[str] = frozenset(
    {
        "ai",
        "llm",
        "gpt",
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
        "staff",
        "talent",
        "union",
        "ibm",
        "aws",
        "amd",
        "rif",
    }
)

# Noise categories: (label, compiled regex)
NOISE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "sports",
        re.compile(
            r"\b(?:nfl|nba|mlb|nhl|mls|ncaa|olympic|playoffs?|quarterback|"
            r"touchdown|home run|world cup|super bowl|draft pick|"
            r"offensive line|coach(?:es|ing)?|athlete|soccer match)\b",
            re.I,
        ),
    ),
    (
        "entertainment",
        re.compile(
            r"\b(?:cannes|palme d'or|box office|album release|"
            r"red carpet|celebrity|tv series|season finale|"
            r"streaming debut|grammy|oscar|emmy|broadway|"
            r"hollywood|movie review|film festival)\b",
            re.I,
        ),
    ),
    (
        "dating",
        re.compile(
            r"\b(?:hinge|tinder|bumble|dating app|dating profile|"
            r"online dating|swipe right|match(?:es|ing)? on)\b",
            re.I,
        ),
    ),
    (
        "local_crime",
        re.compile(
            r"\b(?:murder|homicide|shooting|stabbing|arrested|indicted|"
            r"jailed|sentenced|police say|crime scene|"
            r"book burning|contempt of court)\b",
            re.I,
        ),
    ),
    (
        "shopping",
        re.compile(
            r"\b(?:coupon|black friday|cyber monday|"
            r"deals on amazon|best buys on amazon|"
            r"utterly brilliant.*amazon|shop(?:ping)? guide)\b",
            re.I,
        ),
    ),
    (
        "weather",
        re.compile(
            r"\b(?:forecast|hurricane|tornado|blizzard|"
            r"heat wave|flood warning|inch(?:es)? of rain)\b",
            re.I,
        ),
    ),
    (
        "generic_politics",
        re.compile(
            r"\b(?:primary election questionnaire|"
            r"candidate for (?:san diego|california|district)|"
            r"school board candidate|wins n\.j\. special house election|"
            r"seeks to turn .+ red, unseat|foster care executive order)\b",
            re.I,
        ),
    ),
]

AI_KEYWORDS_SORTED = sorted(AI_KEYWORDS, key=len, reverse=True)
AI_COMPANIES_SORTED = sorted(AI_COMPANIES, key=len, reverse=True)
WORK_KEYWORDS_SORTED = sorted(WORK_KEYWORDS, key=len, reverse=True)
WORKFORCE_SORTED = sorted(WORKFORCE_PHRASES, key=len, reverse=True)

CORPUS_COLUMNS = [
    "article_id",
    "title",
    "url",
    "publication_date",
    "source_domain",
    "year",
    "month",
    "relevance_score",
    "relevance_reason",
    "keep_for_visualization",
    "ai_signals",
    "work_signals",
    "noise_flags",
]


@dataclass
class ScoreResult:
    score: int = 0
    ai_keywords: list[str] = field(default_factory=list)
    ai_companies: list[str] = field(default_factory=list)
    work_keywords: list[str] = field(default_factory=list)
    workforce: list[str] = field(default_factory=list)
    hiring_layoff: list[str] = field(default_factory=list)
    noise: list[str] = field(default_factory=list)

    @property
    def has_ai_signal(self) -> bool:
        return bool(self.ai_keywords or self.ai_companies)

    @property
    def has_work_signal(self) -> bool:
        return bool(self.work_keywords or self.workforce or self.hiring_layoff)

    def all_ai_terms(self) -> list[str]:
        return self.ai_keywords + self.ai_companies

    def all_work_terms(self) -> list[str]:
        return self.work_keywords + self.workforce + self.hiring_layoff


def _normalize_text(*parts: object) -> str:
    chunks: list[str] = []
    for part in parts:
        if part is None or (isinstance(part, float) and pd.isna(part)):
            continue
        s = str(part).strip().lower()
        if s:
            chunks.append(s)
    return " ".join(chunks)


def _term_matches(text: str, term: str) -> bool:
    if term in WORD_BOUNDARY_TERMS:
        return bool(re.search(rf"\b{re.escape(term)}\b", text))
    return term in text


def _find_terms(text: str, terms: list[str]) -> list[str]:
    found: list[str] = []
    for term in terms:
        if _term_matches(text, term):
            found.append(term)
    return found


def _find_pattern_labels(text: str, patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    found: list[str] = []
    for label, pattern in patterns:
        if pattern.search(text):
            found.append(label)
    return found


def _cap_points(count: int, per_item: int, cap: int) -> int:
    return min(count * per_item, cap)


def score_article_text(text: str) -> ScoreResult:
    """Compute relevance score and matched signals from combined title/snippet text."""
    result = ScoreResult()
    if not text:
        return result

    result.ai_keywords = _find_terms(text, AI_KEYWORDS_SORTED)
    result.ai_companies = _find_terms(text, AI_COMPANIES_SORTED)
    result.work_keywords = _find_terms(text, WORK_KEYWORDS_SORTED)
    result.workforce = _find_terms(text, WORKFORCE_SORTED)
    result.hiring_layoff = _find_pattern_labels(text, HIRING_LAYOFF_PATTERNS)
    result.noise = _find_pattern_labels(text, NOISE_PATTERNS)

    points = 0
    points += _cap_points(len(result.ai_keywords), per_item=12, cap=35)
    points += _cap_points(len(result.ai_companies), per_item=15, cap=25)
    points += _cap_points(len(result.work_keywords), per_item=10, cap=25)
    points += _cap_points(len(result.workforce), per_item=8, cap=20)
    points += _cap_points(len(result.hiring_layoff), per_item=14, cap=28)

    if result.has_ai_signal and result.has_work_signal:
        points += 15

    # Strong hiring/layoff + any AI is almost always on-topic
    if result.hiring_layoff and result.has_ai_signal:
        points += 8

    # Layoff/cut stories with workforce language (often no "AI" in headline)
    layoff_verbs = {"layoffs", "laid off", "lays off", "lay off", "job cuts", "job cut"}
    if layoff_verbs.intersection(result.hiring_layoff) and (
        result.workforce or result.work_keywords
    ):
        points += 18

    # Visa / labor-policy headlines
    if "h-1b" in result.hiring_layoff:
        points += 16

    # Penalize obvious off-topic buckets (stronger when topic signals are weak)
    if result.noise:
        pre_noise = points
        if pre_noise < 35:
            points -= 35
        elif pre_noise < 55:
            points -= 22
        else:
            points -= 12

    # Work-only business headlines without AI: keep lower ceiling unless hiring/layoff
    has_strong_labor = bool(
        layoff_verbs.intersection(result.hiring_layoff) or "h-1b" in result.hiring_layoff
    )
    if result.has_work_signal and not result.has_ai_signal and not has_strong_labor:
        points = min(points, 40)

    # AI-only without work: allow moderate scores (product/tech AI news)
    if result.has_ai_signal and not result.has_work_signal:
        points = min(points, 65)

    result.score = max(0, min(100, points))
    return result


def build_relevance_reason(result: ScoreResult) -> str:
    parts: list[str] = []

    if result.ai_keywords:
        parts.append(f"AI keywords: {', '.join(result.ai_keywords)}")
    if result.ai_companies:
        parts.append(f"AI companies: {', '.join(result.ai_companies)}")
    if result.work_keywords:
        parts.append(f"work terms: {', '.join(result.work_keywords)}")
    if result.workforce:
        parts.append(f"workforce: {', '.join(result.workforce)}")
    if result.hiring_layoff:
        parts.append(f"hiring/layoff: {', '.join(result.hiring_layoff)}")
    if result.has_ai_signal and result.has_work_signal:
        parts.append("AI+work intersection")
    if result.noise:
        parts.append(f"noise flagged: {', '.join(result.noise)}")
    if not parts:
        parts.append("no strong title/snippet signals")
    return "; ".join(parts)


def should_keep(result: ScoreResult) -> bool:
    if result.score < KEEP_SCORE_THRESHOLD:
        return False
    # Hard exclude: loud noise with no AI and no hiring/layoff story
    if result.noise and not result.has_ai_signal and not result.hiring_layoff:
        return False
    # Hard exclude: noise-only entertainment/sports/shopping with weak score
    if result.noise and result.score < 55:
        strong_noise = {"sports", "entertainment", "dating", "shopping", "weather"}
        if strong_noise.intersection(result.noise) and not (
            result.has_ai_signal and result.has_work_signal
        ):
            return False
    return True


def score_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []

    for _, row in df.iterrows():
        text = _normalize_text(
            row.get("normalized_title"),
            row.get("title"),
            row.get("snippet"),
        )
        if not text:
            text = _normalize_text(row.get("title"))

        result = score_article_text(text)
        keep = should_keep(result)

        rows.append(
            {
                "article_id": row.get("article_id"),
                "title": row.get("title"),
                "url": row.get("url"),
                "publication_date": row.get("publication_date"),
                "source_domain": row.get("source_domain"),
                "year": row.get("year"),
                "month": row.get("month"),
                "relevance_score": result.score,
                "relevance_reason": build_relevance_reason(result),
                "keep_for_visualization": keep,
                "ai_signals": ", ".join(result.all_ai_terms()),
                "work_signals": ", ".join(result.all_work_terms()),
                "noise_flags": ", ".join(result.noise),
            }
        )

    return pd.DataFrame(rows)


def _top_counts(series: pd.Series, n: int = 15) -> list[tuple[str, int]]:
    counts = series.fillna("").astype(str)
    counter: dict[str, int] = {}
    for value in counts:
        if not value:
            continue
        for item in value.split(", "):
            item = item.strip()
            if item:
                counter[item] = counter.get(item, 0) + 1
    return sorted(counter.items(), key=lambda x: -x[1])[:n]


def print_pipeline_summary(corpus: pd.DataFrame) -> None:
    total = len(corpus)
    kept = corpus[corpus["keep_for_visualization"]]
    retained = len(kept)
    pct = 100.0 * retained / total if total else 0.0

    print("=" * 60)
    print("VISUALIZATION CORPUS PIPELINE")
    print("=" * 60)
    print(f"Rows before filtering: {total}")
    print(f"Rows after filtering:  {retained}")
    print(f"Percentage retained:   {pct:.1f}%")
    print()

    print("Top domains retained:")
    domain_counts = kept["source_domain"].fillna("(unknown)").value_counts().head(15)
    for domain, count in domain_counts.items():
        print(f"  {domain}: {count}")
    print()

    print("Top AI terms retained (keywords + companies):")
    for term, count in _top_counts(kept["ai_signals"], n=15):
        print(f"  {term}: {count}")
    print()

    print(f"Output: {OUTPUT_CSV}")
    print(f"Keep threshold: score >= {KEEP_SCORE_THRESHOLD}")
    print("=" * 60)


def main() -> None:
    if not INPUT_CSV.is_file():
        print(f"Error: input not found: {INPUT_CSV}", file=sys.stderr)
        print("Run: python scripts/prepare_master_dataset.py", file=sys.stderr)
        sys.exit(1)

    print(f"Reading {INPUT_CSV}...")
    df = pd.read_csv(INPUT_CSV)
    print(f"Scoring {len(df)} articles...\n")

    corpus = score_dataframe(df)
    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    corpus.to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    print_pipeline_summary(corpus)


if __name__ == "__main__":
    main()
