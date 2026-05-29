import Link from "next/link";

import { ExploreShell } from "@/components/layout/ExploreShell";
import { ExploreProvider } from "@/components/providers/ExploreProvider";

export default function ExplorePage() {
  return (
    <ExploreProvider>
      <header className="border-b border-line bg-paper px-6 py-3 md:px-8">
        <Link
          href="/"
          className="font-sans text-xs uppercase tracking-[0.14em] text-ink-muted transition hover:text-ink"
        >
          ← AI & Jobs in the News
        </Link>
      </header>
      <main>
        <ExploreShell />
      </main>
    </ExploreProvider>
  );
}
