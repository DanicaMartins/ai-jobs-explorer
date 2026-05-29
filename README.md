# AI & Jobs News Analysis (2020–2026)

Collect and analyze news coverage of how artificial intelligence affects employment—hiring, layoffs, automation, labor policy, and skills—from **2020 through 2026**.

This repository is a scaffold for a Python data project. Collection sources, processing logic, and the public visualization are next steps.

## Data flow

```
News APIs / exports  →  data/raw  →  scripts/  →  data/processed  →  notebooks/ & website/
```

- **Raw**: Unmodified downloads from APIs or exports.
- **Processed**: Cleaned, deduplicated tables ready for analysis and the site.

## Project layout

| Path | Purpose |
|------|---------|
| `data/raw/` | Original article dumps (not committed by default) |
| `data/processed/` | Cleaned datasets for analysis and viz |
| `scripts/` | Fetch and transform utilities (CLI) |
| `notebooks/` | Exploratory analysis (Jupyter) |
| `website/` | Next.js + Tailwind visualization (mock data; see `docs/FRONTEND_ARCHITECTURE.md`) |

## Getting started

Requires **Python 3.11+**.

```bash
cd ai-jobs-news-viz
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Run scripts from the repository root so paths to `data/` resolve correctly.

## Master dataset

**Primary source of truth for analysis and visualizations:**

`data/processed/ai_jobs_master_dataset.csv`

Built from the year-balanced historical corpus plus relevance scoring. One row per article with metadata, relevance scores/labels, title signal fields, and placeholder columns for future topic, framing, and sentiment enrichment.

`keep_for_visualization` is **True** for `high_relevance` and `medium_relevance` rows (~41% of the corpus); **False** for `low_relevance` and `needs_review`.

```bash
python scripts/build_master_dataset.py
```

Requires `mediacloud_year_balanced_clean.csv` and `relevance_audit_year_balanced.csv`. Future pipelines (topic modeling, framing, sentiment, network exports, website data) should read from the master file rather than earlier CSVs.

## Next steps

- Choose news sources and API credentials
- Add fetch/clean scripts under `scripts/`
- Build notebooks and export artifacts for `website/`
