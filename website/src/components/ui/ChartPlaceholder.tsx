import clsx from "clsx";

type ChartPlaceholderProps = {
  label: string;
  hint?: string;
  minHeight?: string;
  className?: string;
};

/**
 * Reserved region for a future chart (visx / force-graph / etc.).
 * No visualization logic yet — layout and interaction wiring only.
 */
export function ChartPlaceholder({
  label,
  hint = "Chart mounts here in a later phase",
  minHeight = "min-h-[280px]",
  className,
}: ChartPlaceholderProps) {
  return (
    <div
      className={clsx(
        "flex flex-col items-center justify-center border border-line bg-paper-muted/50 px-6 py-10 text-center",
        minHeight,
        className,
      )}
      role="img"
      aria-label={`${label} — placeholder`}
    >
      <p className="ui-label text-ink-faint">{label}</p>
      <p className="mt-2 font-serif text-sm text-ink-muted">{hint}</p>
    </div>
  );
}
