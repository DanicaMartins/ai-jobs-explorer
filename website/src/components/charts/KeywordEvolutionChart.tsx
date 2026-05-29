"use client";

import clsx from "clsx";
import { useMemo, useState } from "react";

import { linearScale, linePath } from "@/lib/charts/scales";
import { formatMonthLabel } from "@/lib/data/select-articles";
import { useExploreStore } from "@/lib/store/explore-store";
import type { KeywordSeriesPoint, KeywordTerm } from "@/lib/types";

const MARGIN = { top: 16, right: 16, bottom: 36, left: 36 };
const HEIGHT = 260;
const WIDTH = 720;

interface Props {
  terms: KeywordTerm[];
  series: KeywordSeriesPoint[];
}

export function KeywordEvolutionChart({ terms, series }: Props) {
  const activeKeywords = useExploreStore((s) => s.filters.activeKeywords);
  const toggleKeyword = useExploreStore((s) => s.toggleKeyword);
  const selectKeywordPoint = useExploreStore((s) => s.selectKeywordPoint);

  const [hovered, setHovered] = useState<{ month: string; termId: string } | null>(null);

  const visibleTerms = terms.filter((t) => activeKeywords.includes(t.id));

  const chart = useMemo(() => {
    const months = series.map((s) => s.month);
    const innerW = WIDTH - MARGIN.left - MARGIN.right;
    const innerH = HEIGHT - MARGIN.top - MARGIN.bottom;
    let maxCount = 1;
    for (const point of series) {
      for (const term of visibleTerms) {
        maxCount = Math.max(maxCount, point.counts[term.id] ?? 0);
      }
    }
    const x = linearScale([0, Math.max(months.length - 1, 1)], [0, innerW]);
    const y = linearScale([0, maxCount], [innerH, 0]);

    const lines = visibleTerms.map((term) => ({
      term,
      points: series.map((point, i) => ({
        month: point.month,
        x: x(i),
        y: y(point.counts[term.id] ?? 0),
        count: point.counts[term.id] ?? 0,
        ids: point.article_ids_by_term[term.id] ?? [],
      })),
    }));

    return { innerW, innerH, months, lines, maxCount, x };
  }, [series, visibleTerms]);

  return (
    <div>
      <div className="mb-6 flex flex-wrap gap-2">
        {terms.map((term) => {
          const active = activeKeywords.includes(term.id);
          return (
            <button
              key={term.id}
              type="button"
              onClick={() => toggleKeyword(term.id)}
              className={clsx(
                "flex items-center gap-2 border px-3 py-1.5 font-sans text-xs transition-colors duration-200",
                active
                  ? "border-ink bg-paper-muted text-ink"
                  : "border-line text-ink-muted hover:border-line-strong hover:text-ink",
              )}
            >
              <span
                className="inline-block h-2 w-2 rounded-full"
                style={{ backgroundColor: active ? term.color : "#D4CFC6" }}
              />
              {term.label}
            </button>
          );
        })}
      </div>

      <svg
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        className="w-full"
        role="img"
        aria-label="Keyword evolution over time"
      >
        <g transform={`translate(${MARGIN.left},${MARGIN.top})`}>
          {[0, 0.5, 1].map((t) => {
            const yVal = chart.innerH * (1 - t);
            return (
              <line key={t} x1={0} x2={chart.innerW} y1={yVal} y2={yVal} stroke="#E6E2DB" />
            );
          })}

          {chart.lines.map(({ term, points }) => (
            <g key={term.id}>
              <path
                d={linePath(points)}
                fill="none"
                stroke={term.color}
                strokeWidth={hovered?.termId === term.id ? 2.5 : 1.75}
                opacity={hovered && hovered.termId !== term.id ? 0.35 : 1}
                className="transition-opacity duration-200"
              />
              {points.map((p) =>
                p.count > 0 ? (
                  <circle
                    key={`${term.id}-${p.month}`}
                    cx={p.x}
                    cy={p.y}
                    r={4}
                    fill={term.color}
                    className="cursor-pointer opacity-0 hover:opacity-100"
                    style={{
                      opacity:
                        hovered?.month === p.month && hovered?.termId === term.id ? 1 : 0.001,
                    }}
                    onMouseEnter={() => setHovered({ month: p.month, termId: term.id })}
                    onMouseLeave={() => setHovered(null)}
                    onClick={() =>
                      selectKeywordPoint(
                        p.ids,
                        `${term.label} · ${formatMonthLabel(p.month)} · ${p.count} articles`,
                      )
                    }
                  />
                ) : null,
              )}
            </g>
          ))}

          {chart.months
            .filter((_, i) => i % 12 === 0 || i === chart.months.length - 1)
            .map((month) => {
              const i = chart.months.indexOf(month);
              return (
                <text
                  key={month}
                  x={chart.x(i)}
                  y={chart.innerH + 24}
                  textAnchor="middle"
                  className="fill-ink-faint text-[10px] font-sans"
                >
                  {month.slice(0, 4)}
                </text>
              );
            })}
        </g>
      </svg>

      {hovered && (
        <p className="mt-2 font-sans text-xs text-ink-muted">
          {(() => {
            const line = chart.lines.find((l) => l.term.id === hovered.termId);
            const pt = line?.points.find((p) => p.month === hovered.month);
            if (!line || !pt) return null;
            return `${line.term.label} · ${formatMonthLabel(pt.month)} · ${pt.count} articles — click to filter evidence`;
          })()}
        </p>
      )}
    </div>
  );
}
