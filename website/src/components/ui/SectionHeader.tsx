import clsx from "clsx";

type SectionHeaderProps = {
  kicker?: string;
  title: string;
  description?: string;
  id?: string;
  className?: string;
};

export function SectionHeader({
  kicker,
  title,
  description,
  id,
  className,
}: SectionHeaderProps) {
  return (
    <header className={clsx("space-y-3", className)}>
      {kicker ? <p className="ui-label">{kicker}</p> : null}
      <h2 id={id} className="font-serif text-section-title text-ink">
        {title}
      </h2>
      {description ? (
        <p className="max-w-2xl font-serif text-lg leading-relaxed text-ink-muted">
          {description}
        </p>
      ) : null}
    </header>
  );
}
