import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="border-b border-line bg-paper">
      <div className="editorial-container flex flex-col gap-4 py-8 md:flex-row md:items-end md:justify-between">
        <div className="space-y-2">
          <p className="ui-label">U.S. National Online News · 2020–2026</p>
          <h1 className="font-serif text-display text-ink">
            AI &amp; Jobs in the News
          </h1>
        </div>
        <nav className="font-sans text-sm text-ink-muted" aria-label="Primary">
          <Link
            href="/explore"
            className="underline decoration-line-strong underline-offset-4 transition hover:text-ink"
          >
            Explore the data
          </Link>
        </nav>
      </div>
    </header>
  );
}
