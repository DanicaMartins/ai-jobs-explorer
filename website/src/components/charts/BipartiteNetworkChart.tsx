"use client";

import { useMemo, useState } from "react";

import { curvePath } from "@/lib/charts/scales";
import { useExploreStore } from "@/lib/store/explore-store";
import type { NetworkPair } from "@/lib/types";

const WIDTH = 720;
const HEIGHT = 420;
const TOP_PAIRS = 15;

interface Props {
  pairs: NetworkPair[];
  aiTerms: string[];
  workTerms: string[];
}

export function BipartiteNetworkChart({ pairs, aiTerms, workTerms }: Props) {
  const selectNetworkPair = useExploreStore((s) => s.selectNetworkPair);
  const selectedPair = useExploreStore((s) => s.filters.selectedNetworkPair);
  const [hovered, setHovered] = useState<string | null>(null);

  const topPairs = useMemo(
    () => [...pairs].sort((a, b) => b.weight - a.weight).slice(0, TOP_PAIRS),
    [pairs],
  );

  const layout = useMemo(() => {
    const leftX = 120;
    const rightX = WIDTH - 120;
    const usedAi = [...new Set(topPairs.map((p) => p.ai_term))];
    const usedWork = [...new Set(topPairs.map((p) => p.work_term))];
    const aiY = (term: string) => {
      const i = usedAi.indexOf(term);
      const step = (HEIGHT - 80) / Math.max(usedAi.length - 1, 1);
      return 40 + i * step;
    };
    const workY = (term: string) => {
      const i = usedWork.indexOf(term);
      const step = (HEIGHT - 80) / Math.max(usedWork.length - 1, 1);
      return 40 + i * step;
    };
    const maxWeight = Math.max(...topPairs.map((p) => p.weight), 1);
    return { leftX, rightX, usedAi, usedWork, aiY, workY, maxWeight };
  }, [topPairs]);

  return (
    <div>
      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        className="w-full"
        role="img"
        aria-label="AI and work term co-occurrence network"
      >
        <text x={layout.leftX} y={20} textAnchor="middle" className="fill-ink-faint text-[10px] font-sans uppercase tracking-widest">
          AI terms
        </text>
        <text x={layout.rightX} y={20} textAnchor="middle" className="fill-ink-faint text-[10px] font-sans uppercase tracking-widest">
          Work terms
        </text>

        {topPairs.map((pair) => {
          const key = `${pair.ai_term}|||${pair.work_term}`;
          const x1 = layout.leftX + 60;
          const y1 = layout.aiY(pair.ai_term);
          const x2 = layout.rightX - 60;
          const y2 = layout.workY(pair.work_term);
          const strokeW = 1 + (pair.weight / layout.maxWeight) * 4;
          const isActive =
            hovered === key ||
            (selectedPair?.ai === pair.ai_term && selectedPair?.work === pair.work_term);

          return (
            <path
              key={key}
              d={curvePath(x1, y1, x2, y2)}
              fill="none"
              stroke={isActive ? "#1C1917" : "#8B7355"}
              strokeWidth={strokeW}
              opacity={hovered && hovered !== key ? 0.15 : isActive ? 0.85 : 0.35}
              className="cursor-pointer transition-opacity duration-200"
              onMouseEnter={() => setHovered(key)}
              onMouseLeave={() => setHovered(null)}
              onClick={() =>
                selectNetworkPair(
                  pair.ai_term,
                  pair.work_term,
                  pair.article_ids,
                  `${pair.ai_term} × ${pair.work_term} · ${pair.weight} co-occurrences`,
                )
              }
            />
          );
        })}

        {layout.usedAi.map((term) => (
          <g key={`ai-${term}`}>
            <rect
              x={layout.leftX - 56}
              y={layout.aiY(term) - 14}
              width={112}
              height={28}
              rx={4}
              fill="#F3F1EC"
              stroke="#E6E2DB"
            />
            <text
              x={layout.leftX}
              y={layout.aiY(term) + 4}
              textAnchor="middle"
              className="fill-ink text-[11px] font-sans"
            >
              {term}
            </text>
          </g>
        ))}

        {layout.usedWork.map((term) => (
          <g key={`work-${term}`}>
            <rect
              x={layout.rightX - 56}
              y={layout.workY(term) - 14}
              width={112}
              height={28}
              rx={4}
              fill="#F3F1EC"
              stroke="#E6E2DB"
            />
            <text
              x={layout.rightX}
              y={layout.workY(term) + 4}
              textAnchor="middle"
              className="fill-ink text-[11px] font-sans"
            >
              {term}
            </text>
          </g>
        ))}
      </svg>

      {hovered && (
        <p className="mt-2 font-sans text-xs text-ink-muted">
          {(() => {
            const pair = topPairs.find((p) => `${p.ai_term}|||${p.work_term}` === hovered);
            if (!pair) return null;
            return `${pair.ai_term} × ${pair.work_term} · ${pair.weight} co-occurrences · ${pair.article_ids.length} articles — click to filter evidence`;
          })()}
        </p>
      )}

      <p className="mt-1 font-sans text-xs text-ink-faint">
        Showing top {TOP_PAIRS} curated pairs. Line weight reflects co-occurrence strength.
      </p>
    </div>
  );
}
