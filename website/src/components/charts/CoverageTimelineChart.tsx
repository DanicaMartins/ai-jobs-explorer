"use client";

import clsx from "clsx";
import { useEffect, useRef, useState } from "react";

import { areaPath, bandScale, bandWidth, linearScale, linePath } from "@/lib/charts/scales";
import { formatMonthLabel } from "@/lib/data/select-articles";
import { useExploreStore } from "@/lib/store/explore-store";
import type { CoveragePoint } from "@/lib/types";

const MARGIN = { top: 24, right: 16, bottom: 40, left: 44 };
const HEIGHT = 320;

interface Props {
  data: CoveragePoint[];
}

export function CoverageTimelineChart({ data }: Props) {
  const selectMonth = useExploreStore((s) => s.selectMonth);
  const selectedMonth = useExploreStore((s) => s.filters.selectedMonth);
  const [hovered, setHovered] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(720);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect.width;
      if (w) setWidth(Math.max(w, 400));
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const innerW = width - MARGIN.left - MARGIN.right;
  const innerH = HEIGHT - MARGIN.top - MARGIN.bottom;
  const months = data.map((d) => d.month);
  const maxCount = Math.max(...data.map((d) => d.article_count), 1);
  const x = bandScale(months, [0, innerW], 0.08);
  const bw = bandWidth(months.length, [0, innerW], 0.08);
  const y = linearScale([0, maxCount], [innerH, 0]);

  const points = data.map((d) => ({
    month: d.month,
    x: x(d.month) + bw / 2,
    y: y(d.article_count),
    count: d.article_count,
    ids: d.article_ids,
  }));

  const hoverPoint = points.find((p) => p.month === hovered);

  return (
    <div ref={containerRef} className="relative w-full">
      <svg
        viewBox={`0 0 ${width} ${HEIGHT}`}
        className="w-full"
        role="img"
        aria-label="Monthly article coverage timeline"
        onMouseLeave={() => setHovered(null)}
      >
        <defs>
          <linearGradient id="coverageFill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="#6B7B8C" stopOpacity="0.25" />
            <stop offset="100%" stopColor="#6B7B8C" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        <g transform={`translate(${MARGIN.left},${MARGIN.top})`}>
          {[0, 0.25, 0.5, 0.75, 1].map((t) => {
            const yVal = innerH * (1 - t);
            const count = Math.round(maxCount * t);
            return (
              <g key={t}>
                <line x1={0} x2={innerW} y1={yVal} y2={yVal} stroke="#E6E2DB" />
                <text
                  x={-10}
                  y={yVal + 4}
                  textAnchor="end"
                  className="fill-ink-faint text-[10px] font-sans"
                >
                  {count}
                </text>
              </g>
            );
          })}

          <path
            d={areaPath(
              points.map((p) => ({ x: p.x, y: p.y })),
              innerH,
            )}
            fill="url(#coverageFill)"
          />
          <path
            d={linePath(points.map((p) => ({ x: p.x, y: p.y })))}
            fill="none"
            stroke="#6B7B8C"
            strokeWidth={2}
          />

          {points.map((p) => (
            <g key={p.month}>
              <rect
                x={p.x - bw / 2}
                y={0}
                width={bw}
                height={innerH}
                fill="transparent"
                className="cursor-pointer"
                onMouseEnter={() => setHovered(p.month)}
                onClick={() =>
                  selectMonth(
                    p.month,
                    p.ids,
                    `${formatMonthLabel(p.month)} · ${p.count} articles`,
                  )
                }
              />
              <circle
                cx={p.x}
                cy={p.y}
                r={selectedMonth === p.month || hovered === p.month ? 5 : 3}
                fill={selectedMonth === p.month ? "#1C1917" : "#6B7B8C"}
                className="pointer-events-none transition-all duration-200"
              />
            </g>
          ))}

          {points
            .filter((_, i) => i % 12 === 0 || i === points.length - 1)
            .map((p) => (
              <text
                key={`label-${p.month}`}
                x={p.x}
                y={innerH + 24}
                textAnchor="middle"
                className="fill-ink-faint text-[10px] font-sans"
              >
                {p.month.slice(0, 4)}
              </text>
            ))}
        </g>
      </svg>

      {hoverPoint && (
        <div className="pointer-events-none absolute left-0 top-4 rounded border border-line bg-paper px-3 py-2 font-sans text-xs text-ink">
          <span className="font-medium">{formatMonthLabel(hoverPoint.month)}</span>
          <span className="text-ink-muted"> · {hoverPoint.count} articles</span>
        </div>
      )}

      <p className="mt-2 font-sans text-xs text-ink-faint">
        Click a month to filter the evidence panel. Volume reflects retained corpus size, not total
        media output.
      </p>
    </div>
  );
}
