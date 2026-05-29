# Scripts

Place command-line utilities here for fetching and transforming articles—for example `fetch_articles.py` (download into `data/raw`) and `clean_articles.py` (write analysis-ready files to `data/processed`). Run them from the repository root.

## Media Cloud field test

Evaluate whether Media Cloud fits the project before building a full collector:

```bash
cp .env.example .env   # add MEDIACLOUD_API_KEY from https://search.mediacloud.org/
pip install -r requirements.txt
python scripts/test_mediacloud_fields.py
```

Writes `data/raw/mediacloud_test_fields.csv` and prints available API fields plus a short summary.

## Media Cloud stage 1 (quota-safe, 1 API call)

First step in the staged collection pipeline (20 articles only):

```bash
python scripts/test_mediacloud_stage1.py
```

- **1 request:** `story_sample(limit=20)` only — no `story_count`, `languages`, or pagination
- Output: `data/raw/mediacloud_stage1_20.csv`

## Media Cloud stage 2 (quota-safe, 1 API call)

Validate the same query on 200 articles (title + metadata only):

```bash
python scripts/test_mediacloud_stage2.py
```

- **1 request:** `story_sample(limit=200)` only
- Output: `data/raw/mediacloud_stage2_200.csv`
- Prints URL/domain/date checks and duplicate URL count

## Optional: probe story_list page size

Before Stage 3, confirm your API key accepts `page_size=1000`:

```bash
python scripts/probe_story_list_pagesize.py
```

- **1 request:** single `story_list` page — does not save a dataset

## Media Cloud stage 3 (~5 API calls, 5,000 articles)

Larger sample for cleaning and first visualizations (not the full final harvest):

```bash
python scripts/test_mediacloud_stage3.py
```

- **~5 requests:** `story_list` with `page_size=1000`, up to 5 pages (same ordered result list)
- Output: `data/raw/mediacloud_stage3_5000.csv`
- Saves `data/raw/mediacloud_stage3_resume_token.txt` when more pages exist (for Stage 4)

## Media Cloud stage 4 (~5–10 API calls, next 5,000 articles)

Collects **pages 6–10** of the same query (not a new random sample):

```bash
python scripts/test_mediacloud_stage4.py
```

- **~5 requests** if `mediacloud_stage3_resume_token.txt` exists (start at page 6)
- **~10 requests** otherwise: 5 advance-skip calls (walk pages 1–5 without saving) + 5 collect calls
- Output: `data/raw/mediacloud_stage4_5000.csv`
- Skips URLs/article IDs already in Stage 3 when building the Stage 4 file
- Does not overwrite Stage 1–3 files

## Combine and deduplicate Stages 1–4 (no API calls)

Quick refresh after collection (no derived columns):

```bash
python scripts/deduplicate_mediacloud.py
```

- Reads all four `data/raw/mediacloud_stage*.csv` files (if present)
- Deduplicates by URL, then `article_id`, then title + `publication_date`
- Output: `data/processed/mediacloud_clean_combined.csv`
- Reports how many **new unique** articles Stage 4 added

## Analysis: prepare master dataset (no API calls)

**Recommended entry point for notebooks and visualizations:**

```bash
python scripts/prepare_master_dataset.py
```

- Inputs: `data/raw/mediacloud_stage1_20.csv` through `mediacloud_stage4_5000.csv` (skips missing files with a warning)
- Outputs:
  - `data/processed/mediacloud_combined_raw.csv` — all stages stacked (includes duplicates)
  - `data/processed/mediacloud_clean_combined.csv` — deduplicated master file with `year`, `month`, `normalized_title`
- Prints data-quality summary (date range, domains, missing fields)
- Does not call Media Cloud or scrape URLs

## Relevance audit (no API calls)

Score how well article titles match AI + jobs/work topics before building viz datasets:

```bash
python scripts/relevance_audit.py
```

- Input: `data/processed/mediacloud_clean_combined.csv`
- Output: `data/processed/relevance_audit.csv`
- Sample files (50 random each): `relevance_audit_sample_high.csv`, `_medium.csv`, `_low.csv`

## Relevance audit v2 (broader lexicon, no API calls)

Expanded title-based audit before further collection or visualization:

```bash
python scripts/relevance_audit_v2.py
```

- Input: `data/processed/mediacloud_clean_combined.csv`
- Output: `data/processed/relevance_audit_v2.csv`
- Summary: `data/processed/relevance_audit_v2_summary.txt` (category stats + recommendation)
- Sample files (100 random each): `sample_high_relevance.csv`, `sample_ai_only.csv`, `sample_work_only.csv`, `sample_needs_review.csv`
- Categories: `high_relevance`, `ai_only`, `work_only`, `needs_review` (v1 remains for comparison)

## Visualization corpus (relevance scoring pipeline)

Build the final scored corpus for charts and dashboards:

```bash
python scripts/build_visualization_corpus.py
```

- Input: `data/processed/mediacloud_clean_combined.csv`
- Output: `data/processed/visualization_corpus.csv` (all articles, with `keep_for_visualization` flag)
- Scores titles/snippets using AI keywords, AI company names, work/job terms, workforce language, and hiring/layoff patterns
- Applies noise penalties (sports, entertainment, dating, crime, shopping, weather, generic politics)
- Prints rows before/after filter, retention %, top retained domains, top AI terms

## Relevance threshold analysis (read-only)

Analyze score cutoffs on the existing visualization corpus before choosing a filter:

```bash
python scripts/analyze_relevance_thresholds.py
```

- Input: `data/processed/visualization_corpus.csv` (not modified)
- Output: `data/processed/threshold_analysis.txt`
- Sample files (100 random each at cutoff): `sample_score_20.csv`, `sample_score_30.csv`, `sample_score_40.csv`, `sample_score_45.csv`
- Prints cumulative counts for score >= 10, 20, 25, 30, 35, 40, 45, 50

## Year-balanced collection (primary historical dataset)

Collect up to 1,000 articles per calendar year via randomized `story_sample` (with `story_list` asc fallback if needed):

```bash
python scripts/collect_mediacloud_by_year.py
```

- Same query and US National Online News collection as Stages 1–4
- Raw per year: `data/raw/mediacloud_year_2020.csv` … `mediacloud_year_2026.csv`
- Combined raw: `data/processed/mediacloud_year_balanced_raw.csv`
- Deduplicated clean: `data/processed/mediacloud_year_balanced_clean.csv` (includes `collection_year_bucket`, `year`, `month`, `normalized_title`)
- ~7 API calls if all `story_sample` succeed; more if asc fallbacks run
- Does **not** overwrite Stage 1–4 files
- Use this for **2020–2026 historical** visualizations; treat `mediacloud_clean_combined.csv` (Stage 3/4) as a recent-news slice only

## Year-balanced relevance audit (no API calls)

Score the balanced historical corpus with the same pipeline as `build_visualization_corpus.py`:

```bash
python scripts/relevance_audit_year_balanced.py
```

- Input: `data/processed/mediacloud_year_balanced_clean.csv`
- Output: `data/processed/relevance_audit_year_balanced.csv`
- Samples (100 random each): `sample_high_relevance.csv`, `sample_medium_relevance.csv`, `sample_low_relevance.csv`, `sample_needs_review.csv`
- Prints category counts, year distribution per category, top AI/work terms

## Master dataset (source of truth)

Merge year-balanced corpus + relevance audit into one analysis file:

```bash
python scripts/build_master_dataset.py
```

- Inputs: `mediacloud_year_balanced_clean.csv`, `relevance_audit_year_balanced.csv`
- Output: `data/processed/ai_jobs_master_dataset.csv`
- Includes metadata, relevance fields, signal columns, and null placeholders for topic/frame/sentiment
- Future analysis and viz scripts should read from the master file only

## Visualization datasets (no API calls)

Build chart-ready exports from the master dataset for the five explore-page visualizations:

```bash
python scripts/create_visualization_datasets.py
```

- Input: `data/processed/ai_jobs_master_dataset.csv` (rows where `keep_for_visualization == True` only)
- Outputs under `data/visualizations/`:
  - `coverage_timeline.csv` — monthly article volume
  - `topic_keyword_evolution.csv` — AI/work/curated keywords over time
  - `narrative_framing.csv` — rule-based narrative frames by month
  - `ai_work_language_network.csv` — AI×work term co-occurrence edges by year
  - `article_evidence.json` — per-article metadata for the evidence panel
- Uses title + metadata only (no scraping, no new data collection)
- Reuses signal lexicons from `build_visualization_corpus.py`
- Prints summary stats (date range, row counts, top frames/keywords/network pairs)

## Frontend-ready cleanup (no API calls)

Apply a light cleanup pass before wiring the website:

```bash
python scripts/clean_visualization_datasets_for_frontend.py
```

- Input: `data/visualizations/` (raw exports from `create_visualization_datasets.py`)
- Output: `data/visualizations/frontend_ready/` (does not overwrite raw files)
- Merges near-duplicate terms (job/jobs, layoffs variants, hiring variants, etc.)
- Drops noisy labels (e.g. `intel` false positives), keeps top 12 keywords
- Collapses sparse narrative frames into **Other** (keeps 5 primary frames)
- Prunes network to top 24 meaningful AI×work pairs
- Normalizes `article_evidence.json` to match cleaned chart labels
