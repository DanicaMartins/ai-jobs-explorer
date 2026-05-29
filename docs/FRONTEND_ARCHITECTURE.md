# Frontend architecture — AI & Jobs news visualization

Next.js + Tailwind starter for an editorial data-exploration site. **Mock JSON only** — no CSV or API wiring yet. **No charts implemented** — placeholders only.

## Stack

| Layer | Choice | Rationale |
|-------|--------|-----------|
| Framework | **Next.js 15 App Router** | SSR landing, client-heavy explore page, future static JSON export |
| Styling | **Tailwind CSS** | Editorial tokens, minimal chrome |
| State | **Zustand** | Cross-viz filters + evidence panel without prop drilling |
| Charts (phase 2) | **@visx/visx** + **d3** | Custom editorial typography-friendly charts |
| Network (phase 2) | **react-force-graph-2d** | AI×work co-occurrence graph |
| Fonts | **Newsreader** (serif) + **Instrument Sans** (UI) | NYT / Anthropic-adjacent calm editorial feel |

## Folder structure

```
website/
├── src/
│   ├── app/
│   │   ├── layout.tsx          # Root fonts + metadata
│   │   ├── page.tsx            # Landing
│   │   ├── globals.css         # Editorial base styles
│   │   └── explore/
│   │       └── page.tsx        # Main viz shell
│   ├── components/
│   │   ├── layout/             # SiteHeader, SiteFooter, ExploreShell, ArticleEvidencePanel
│   │   ├── sections/           # One component per viz (placeholders)
│   │   ├── ui/                 # Divider, SectionHeader, ChartPlaceholder
│   │   └── providers/          # ExploreProvider (mock data bootstrap)
│   ├── data/mock/
│   │   └── explore-datasets.json
│   └── lib/
│       ├── types/index.ts      # JSON schemas as TypeScript
│       ├── store/explore-store.ts
│       └── data/load-mock-datasets.ts
├── tailwind.config.ts          # paper / ink / line / accent tokens
└── package.json
```

## Component hierarchy

```
RootLayout
├── HomePage
│   ├── SiteHeader
│   ├── hero copy
│   └── SiteFooter
└── ExplorePage
    └── ExploreProvider
        ├── SiteHeader
        ├── ExploreShell
        │   ├── section nav (sticky)
        │   ├── CoverageTimelineSection → ChartPlaceholder
        │   ├── TopicEvolutionSection   → ChartPlaceholder
        │   ├── NarrativeFramingSection → frame cards + ChartPlaceholder
        │   ├── LanguageNetworkSection  → ChartPlaceholder
        │   └── ArticleEvidencePanel    (persistent right rail)
        └── SiteFooter
```

## Page layout

- **Landing (`/`)**: Single column, max-width editorial (~72rem), large serif headline, minimal nav link to explore.
- **Explore (`/explore`)**: Two-column on large screens — scrollable viz stack left, fixed-width **Evidence panel** right (~22rem). Section nav sticks under header.
- **Visual system**: Off-white `#FAF8F5`, thin `#E6E2DB` dividers, muted `#6B6560` body secondary, accent `#8B7355`.

## State management (Zustand)

Global store: `src/lib/store/explore-store.ts`

| State | Purpose |
|-------|---------|
| `datasets` | Loaded mock (later: JSON from `/public/data/`) |
| `activeSection` | Scroll-spy / nav highlight |
| `filters.monthRange` | Timeline brush → filter topics/network |
| `filters.selectedTopicId` | Topic evolution selection |
| `filters.selectedFrameId` | Narrative framing selection |
| `filters.selectedNetworkNodeId` | Network node selection |
| `filters.highlightedArticleIds` | Batch for evidence list |
| `evidenceArticleId` + `evidencePanelOpen` | Persistent evidence panel |

**Interaction flow (planned):**

1. User brushes timeline → updates `monthRange` → downstream charts filter.
2. User clicks topic / frame / network node → sets filter + `highlightedArticleIds` → opens first article in evidence panel.
3. Evidence panel lists related headlines; click swaps `evidenceArticleId`.
4. `resetFilters()` clears cross-viz state.

No URL sync in phase 1; add `nuqs` or search params in phase 2 for shareable views.

## Sample JSON schemas

Defined in `src/lib/types/index.ts` and exemplified in `src/data/mock/explore-datasets.json`:

- **`Article`** — corpus row (id, title, url, dates, signals, score)
- **`CoverageTimelineDataset`** — `{ meta, series[{ month, article_count }] }`
- **`TopicEvolutionDataset`** — `{ meta.topics[], series[{ month, topics{} }] }`
- **`NarrativeFramingDataset`** — `{ frames[], articles_by_frame{} }`
- **`LanguageNetworkDataset`** — `{ nodes[], edges[], term_articles{} }`
- **`ExploreDatasets`** — bundle of all above + `articles[]`

Future pipeline: Python exports `public/data/explore-datasets.json` from `mediacloud_year_balanced_clean.csv` + analytics scripts.

## Chart library recommendation

| Viz | Library | Notes |
|-----|---------|-------|
| Coverage Timeline | **visx** (`@visx/xychart` or custom `AreaClosed`) | Brush via `@visx/brush`; editorial axes |
| Topic Evolution | **visx** stacked area or stream | Color tokens from `viz.*` |
| Narrative Framing | **visx** `BarStack` or simple horizontal bars | Frame cards already wired for click |
| Language Network | **react-force-graph-2d** | Node color by `group`: ai / work / bridge |

Avoid heavy chart suites (Recharts defaults feel SaaS, not editorial). visx keeps full control over serif-adjacent labels and muted palettes.

## Interaction architecture

```mermaid
flowchart LR
  subgraph inputs [User actions]
    TL[Timeline brush]
    TP[Topic click]
    NF[Frame click]
    NN[Network node]
  end
  subgraph store [Zustand explore-store]
    F[filters]
    E[evidenceArticleId]
  end
  subgraph outputs [Views]
    V1[Coverage]
    V2[Topics]
    V3[Framing]
    V4[Network]
    EP[Evidence Panel]
  end
  TL --> F
  TP --> F
  NF --> F
  NN --> F
  F --> V2
  F --> V3
  F --> V4
  F --> E
  E --> EP
```

## Phase roadmap

1. **Now** — Layout, types, mock data, store, evidence panel wiring (narrative frames clickable).
2. **Phase 2** — Install visx + force-graph; replace `ChartPlaceholder` per section.
3. **Phase 3** — Python export → `public/data/`; swap `loadMockDatasets` for fetch.
4. **Phase 4** — URL state, accessibility audit, performance (virtualize evidence list).

## Run locally

```bash
cd website
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) and [http://localhost:3000/explore](http://localhost:3000/explore).

## Data source note

Use **`mediacloud_year_balanced_clean.csv`** as the primary historical corpus. Treat **`mediacloud_clean_combined.csv`** (Stage 3/4) as a recent-news slice only.
