/**
 * Bundle frontend_ready CSV/JSON into a single explore-datasets.json for the website.
 * Run: node scripts/build-explore-data.mjs
 */

import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";
import Papa from "papaparse";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(__dirname, "../..");
const INPUT_DIR = path.join(REPO_ROOT, "data/visualizations/frontend_ready");
const OUTPUT_PATH = path.join(__dirname, "../public/data/explore-datasets.json");

const FRAME_MAP = {
  "Job loss / displacement": {
    id: "job_loss",
    label: "Job Loss",
    description: "Displacement, layoffs, and automation replacing workers.",
  },
  "AI companies / industry": {
    id: "ai_industry",
    label: "AI Industry",
    description: "Tech companies, chips, earnings, and industry moves.",
  },
  "Skills / reskilling": {
    id: "skills",
    label: "Skills / Reskilling",
    description: "Training, upskilling, and workforce adaptation.",
  },
  "Hiring / recruiting": {
    id: "hiring",
    label: "Hiring",
    description: "Recruiting, talent, headcount, and job creation.",
  },
  "Future of work": {
    id: "future_of_work",
    label: "Future of Work",
    description: "Workplace change, remote work, and knowledge work.",
  },
  Other: {
    id: "other",
    label: "Other",
    description: "Policy, wages, productivity, and mixed frames.",
  },
};

const KEYWORD_COLORS = {
  AI: "#6B7B8C",
  jobs: "#8B7355",
  layoffs: "#9A6B6B",
  workers: "#7A8B7E",
  hiring: "#6B8099",
  skills: "#8B7B9E",
  automation: "#5C6B5A",
  ChatGPT: "#7B8FA3",
  Microsoft: "#8C8A7E",
  "artificial intelligence": "#6E7F8D",
  "generative ai": "#7A8794",
  workforce: "#9B8575",
  reskilling: "#8A9B8E",
};

const FOCUS_KEYWORDS = [
  "AI",
  "jobs",
  "layoffs",
  "workers",
  "hiring",
  "skills",
  "automation",
  "ChatGPT",
  "Microsoft",
  "artificial intelligence",
];

function readCsv(filename) {
  const text = fs.readFileSync(path.join(INPUT_DIR, filename), "utf8");
  const parsed = Papa.parse(text, { header: true, skipEmptyLines: true });
  return parsed.data;
}

function splitIds(value) {
  if (!value) return [];
  return String(value)
    .split(";")
    .map((s) => s.trim())
    .filter(Boolean);
}

function uniqueIds(ids) {
  return [...new Set(ids)];
}

function slugKeyword(label) {
  return label.toLowerCase().replace(/\s+/g, "_");
}

function buildCoverage(rows) {
  return rows.map((row) => ({
    month: row.month,
    year: Number(row.year),
    article_count: Number(row.article_count),
    article_ids: splitIds(row.article_ids),
  }));
}

function buildKeywords(rows) {
  const termTotals = {};
  const byMonth = {};

  for (const row of rows) {
    const label = row.keyword;
    const id = slugKeyword(label);
    if (!FOCUS_KEYWORDS.includes(label)) continue;

    termTotals[id] = termTotals[id] || { id, label, color: KEYWORD_COLORS[label] || "#8B7355", total: 0 };
    termTotals[id].total += Number(row.article_count);

    if (!byMonth[row.month]) {
      byMonth[row.month] = { month: row.month, counts: {}, article_ids_by_term: {} };
    }
    const bucket = byMonth[row.month];
    bucket.counts[id] = (bucket.counts[id] || 0) + Number(row.article_count);
    bucket.article_ids_by_term[id] = uniqueIds([
      ...(bucket.article_ids_by_term[id] || []),
      ...splitIds(row.article_ids),
    ]);
  }

  const terms = Object.values(termTotals)
    .sort((a, b) => b.total - a.total)
    .map(({ id, label, color }) => ({ id, label, color }));

  const series = Object.keys(byMonth)
    .sort()
    .map((month) => byMonth[month]);

  return { terms, series };
}

function buildFraming(rows) {
  const frameTotals = {};
  const byMonth = {};
  const articlesByFrame = {};

  for (const row of rows) {
    const mapped = FRAME_MAP[row.frame] || FRAME_MAP.Other;
    const frameId = mapped.id;

    frameTotals[frameId] = frameTotals[frameId] || { ...mapped, total_count: 0 };
    frameTotals[frameId].total_count += Number(row.article_count);

    if (!byMonth[row.month]) {
      byMonth[row.month] = { month: row.month, counts: {}, article_ids_by_frame: {} };
    }
    const bucket = byMonth[row.month];
    bucket.counts[frameId] = (bucket.counts[frameId] || 0) + Number(row.article_count);
    bucket.article_ids_by_frame[frameId] = uniqueIds([
      ...(bucket.article_ids_by_frame[frameId] || []),
      ...splitIds(row.article_ids),
    ]);

    articlesByFrame[frameId] = uniqueIds([
      ...(articlesByFrame[frameId] || []),
      ...splitIds(row.article_ids),
    ]);
  }

  const frameOrder = ["job_loss", "ai_industry", "skills", "hiring", "future_of_work", "other"];
  const frames = frameOrder
    .filter((id) => frameTotals[id])
    .map((id) => {
      const f = frameTotals[id];
      return {
        id: f.id,
        label: f.label,
        description: f.description,
        total_count: f.total_count,
      };
    });

  const by_month = Object.keys(byMonth)
    .sort()
    .map((month) => byMonth[month]);

  return { frames, by_month, articles_by_frame: articlesByFrame };
}

function buildNetwork(rows) {
  const pairMap = {};

  for (const row of rows) {
    const key = `${row.ai_term}|||${row.work_term}`;
    if (!pairMap[key]) {
      pairMap[key] = {
        ai_term: row.ai_term,
        work_term: row.work_term,
        weight: 0,
        article_ids: [],
      };
    }
    pairMap[key].weight += Number(row.cooccurrence_count);
    pairMap[key].article_ids = uniqueIds([
      ...pairMap[key].article_ids,
      ...splitIds(row.article_ids),
    ]);
  }

  const pairs = Object.values(pairMap).sort((a, b) => b.weight - a.weight);
  const ai_terms = [...new Set(pairs.map((p) => p.ai_term))].sort();
  const work_terms = [...new Set(pairs.map((p) => p.work_term))].sort();

  return { pairs, ai_terms, work_terms };
}

function buildIndexes(articles, coverage) {
  const articles_by_id = {};
  const articles_by_month = {};

  for (const article of articles) {
    articles_by_id[article.article_id] = article;
  }

  for (const point of coverage) {
    articles_by_month[point.month] = point.article_ids;
  }

  return { articles_by_id, articles_by_month };
}

function main() {
  const coverageRows = readCsv("coverage_timeline.csv");
  const keywordRows = readCsv("topic_keyword_evolution.csv");
  const framingRows = readCsv("narrative_framing.csv");
  const networkRows = readCsv("ai_work_language_network.csv");
  const articles = JSON.parse(
    fs.readFileSync(path.join(INPUT_DIR, "article_evidence.json"), "utf8"),
  );

  const coverage = buildCoverage(coverageRows);
  const keywords = buildKeywords(keywordRows);
  const framing = buildFraming(framingRows);
  const network = buildNetwork(networkRows);

  const dates = articles.map((a) => a.publication_date).sort();

  const payload = {
    meta: {
      total_articles: articles.length,
      date_range: {
        start: dates[0] || "2020-01-01",
        end: dates[dates.length - 1] || "2026-12-31",
      },
    },
    coverage,
    keywords,
    framing,
    network,
    articles: articles.map((a) => ({
      ...a,
      source_domain: a.source_domain || a.source_name || "",
    })),
    indexes: buildIndexes(articles, coverage),
  };

  fs.mkdirSync(path.dirname(OUTPUT_PATH), { recursive: true });
  fs.writeFileSync(OUTPUT_PATH, JSON.stringify(payload, null, 2));
  console.log(`Wrote ${OUTPUT_PATH}`);
  console.log(`  Articles: ${articles.length}`);
  console.log(`  Coverage months: ${coverage.length}`);
  console.log(`  Keywords: ${keywords.terms.length}`);
  console.log(`  Frames: ${framing.frames.length}`);
  console.log(`  Network pairs: ${network.pairs.length}`);
}

main();
