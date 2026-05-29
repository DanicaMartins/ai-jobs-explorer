export function SiteFooter() {
  return (
    <footer className="border-t border-line bg-paper">
      <div className="editorial-container py-10">
        <p className="font-sans text-xs leading-relaxed text-ink-faint">
          Prototype UI — mock data only. Future releases will use the year-balanced
          Media Cloud corpus (
          <code className="text-ink-muted">mediacloud_year_balanced_clean.csv</code>
          ).
        </p>
      </div>
    </footer>
  );
}
