/** Simple linear scale for SVG charts. */
export function linearScale(
  domain: [number, number],
  range: [number, number],
): (value: number) => number {
  const [d0, d1] = domain;
  const [r0, r1] = range;
  if (d1 === d0) return () => (r0 + r1) / 2;
  return (value: number) => r0 + ((value - d0) / (d1 - d0)) * (r1 - r0);
}

export function bandScale(
  domain: string[],
  range: [number, number],
  padding = 0.15,
): (value: string) => number {
  const [r0, r1] = range;
  const step = (r1 - r0) / domain.length;
  const bandwidth = step * (1 - padding);
  const map = new Map(domain.map((d, i) => [d, r0 + i * step + (step - bandwidth) / 2]));
  return (value: string) => map.get(value) ?? r0;
}

export function bandWidth(domainLength: number, range: [number, number], padding = 0.15): number {
  const step = (range[1] - range[0]) / domainLength;
  return step * (1 - padding);
}

/** Build smooth area path from points. */
export function areaPath(
  points: { x: number; y: number }[],
  baseline: number,
): string {
  if (points.length === 0) return "";
  const line = points.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x} ${p.y}`).join(" ");
  const base = `L ${points[points.length - 1].x} ${baseline} L ${points[0].x} ${baseline} Z`;
  return `${line} ${base}`;
}

export function linePath(points: { x: number; y: number }[]): string {
  return points.map((p, i) => `${i === 0 ? "M" : "L"} ${p.x} ${p.y}`).join(" ");
}

/** Quadratic bezier between two nodes at different x positions. */
export function curvePath(x1: number, y1: number, x2: number, y2: number): string {
  const cx = (x1 + x2) / 2;
  return `M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`;
}
