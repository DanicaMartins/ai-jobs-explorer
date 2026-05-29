"""
Combine and deduplicate Media Cloud Stage 1–4 CSV exports.

No API calls — reads local files only, writes one cleaned file for analysis.
Run after each collection stage to refresh the combined dataset.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# Configuration — input and output paths (relative to project root)
# ---------------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parent.parent
STAGE1_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage1_20.csv"
STAGE2_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage2_200.csv"
STAGE3_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage3_5000.csv"
STAGE4_CSV = REPO_ROOT / "data" / "raw" / "mediacloud_stage4_5000.csv"
OUTPUT_CSV = REPO_ROOT / "data" / "processed" / "mediacloud_clean_combined.csv"

STAGE4_TARGET_ROWS = 5000


def _is_present(value) -> bool:
    """True if a cell has a usable non-empty string value."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return False
    return bool(str(value).strip())


def _normalize_title(title) -> str:
    """Lowercase and collapse whitespace for fallback deduplication."""
    if not _is_present(title):
        return ""
    return " ".join(str(title).strip().lower().split())


def _build_dedup_key(row: pd.Series) -> str:
    """
    One key per row, with priority:
      1. url (if present)
      2. article_id (if url missing)
      3. normalized title + publication_date (if both above missing)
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


def _read_stage(path: Path, label: str) -> pd.DataFrame | None:
    if not path.is_file():
        print(f"Warning: not found, skipping — {path}")
        return None
    df = pd.read_csv(path)
    df["source_file"] = label
    return df


def load_stage_files() -> tuple[pd.DataFrame, list[str], int, int]:
    """Returns combined frame, loaded descriptions, stage3 rows, stage4 rows."""
    frames: list[pd.DataFrame] = []
    loaded: list[str] = []
    stage3_rows = 0
    stage4_rows = 0

    for path, label in [
        (STAGE1_CSV, "stage1"),
        (STAGE2_CSV, "stage2"),
        (STAGE3_CSV, "stage3"),
        (STAGE4_CSV, "stage4"),
    ]:
        df = _read_stage(path, label)
        if df is not None:
            frames.append(df)
            loaded.append(f"{path.name} ({len(df)} rows)")
            if label == "stage3":
                stage3_rows = len(df)
            if label == "stage4":
                stage4_rows = len(df)

    if not frames:
        print(
            "Error: no input files found. Run Stage 1–4 collectors first.",
            file=sys.stderr,
        )
        sys.exit(1)

    combined = pd.concat(frames, ignore_index=True, sort=False)
    return combined, loaded, stage3_rows, stage4_rows


def load_stages_without_stage4() -> pd.DataFrame:
    """Stages 1–3 only — used to measure net-new articles from Stage 4."""
    frames: list[pd.DataFrame] = []
    for path, label in [
        (STAGE1_CSV, "stage1"),
        (STAGE2_CSV, "stage2"),
        (STAGE3_CSV, "stage3"),
    ]:
        df = _read_stage(path, label)
        if df is not None:
            frames.append(df)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True, sort=False)


def deduplicate(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["_dedup_key"] = df.apply(_build_dedup_key, axis=1)
    df_clean = df.drop_duplicates(subset=["_dedup_key"], keep="first")
    return df_clean.drop(columns=["_dedup_key"])


def print_summary(
    df_before: pd.DataFrame,
    df_after: pd.DataFrame,
    loaded: list[str],
    stage4_rows: int,
    stage4_api_requests: int | None,
    new_unique_from_stage4: int,
) -> None:
    removed = len(df_before) - len(df_after)

    dates = pd.to_datetime(df_after["publication_date"], errors="coerce").dropna()
    if dates.empty:
        date_range = "N/A"
    else:
        date_range = f"{dates.min().date()} .. {dates.max().date()}"

    n_unique_domains = df_after["source_domain"].nunique()
    top_domains = df_after["source_domain"].value_counts().head(15)

    api_line = (
        str(stage4_api_requests)
        if stage4_api_requests is not None
        else "(run test_mediacloud_stage4.py to see actual count)"
    )

    print("=" * 60)
    print("DEDUPLICATION SUMMARY (Stages 1 + 2 + 3 + 4)")
    print("=" * 60)
    print("Input files loaded:")
    for item in loaded:
        print(f"  - {item}")
    print()
    print(f"1. Stage 4 raw rows saved: {stage4_rows}")
    print(f"2. Estimated API requests used (Stage 4): {api_line}")
    print(f"3. Total rows before deduplication: {len(df_before)}")
    print(f"4. Total unique rows after deduplication: {len(df_after)}")
    print(f"5. New unique articles added by Stage 4: {new_unique_from_stage4}")
    print(f"6. Duplicates removed: {removed}")
    print(f"7. Date range: {date_range}")
    print(f"8. Unique source domains: {n_unique_domains}")
    print("9. Top 15 source domains:")
    for domain, count in top_domains.items():
        print(f"     {domain}: {count}")
    print("=" * 60)


def main() -> None:
    df_combined, loaded, _stage3_rows, stage4_rows = load_stage_files()
    print(f"Combined {len(df_combined)} rows from {len(loaded)} file(s).\n")

    df_before_stage4 = load_stages_without_stage4()
    unique_before_stage4 = len(deduplicate(df_before_stage4)) if len(df_before_stage4) else 0

    df_clean = deduplicate(df_combined)
    new_unique_from_stage4 = len(df_clean) - unique_before_stage4

    # Optional: read last Stage 4 request count if written by collector (not required)
    stage4_api_requests = None
    meta_path = REPO_ROOT / "data" / "raw" / "mediacloud_stage4_meta.txt"
    if meta_path.is_file():
        try:
            stage4_api_requests = int(meta_path.read_text(encoding="utf-8").strip())
        except ValueError:
            pass

    OUTPUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df_clean.to_csv(OUTPUT_CSV, index=False)
    print(f"Wrote {OUTPUT_CSV}\n")

    print_summary(
        df_combined,
        df_clean,
        loaded,
        stage4_rows,
        stage4_api_requests,
        new_unique_from_stage4,
    )


if __name__ == "__main__":
    main()
