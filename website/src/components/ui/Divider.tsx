import clsx from "clsx";

type DividerProps = {
  className?: string;
  strong?: boolean;
};

export function Divider({ className, strong }: DividerProps) {
  return (
    <hr
      className={clsx(
        "border-0 border-t",
        strong ? "border-line-strong" : "border-line",
        className,
      )}
      aria-hidden
    />
  );
}
