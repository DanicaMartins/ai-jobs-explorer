import Link from "next/link";

import { SiteFooter } from "@/components/layout/SiteFooter";
import { SiteHeader } from "@/components/layout/SiteHeader";
import { Divider } from "@/components/ui/Divider";

export default function HomePage() {
  return (
    <>
      <SiteHeader />
      <main className="editorial-container py-16 md:py-24">
        <div className="max-w-3xl space-y-8">
          <p className="font-serif text-xl leading-relaxed text-ink-muted md:text-2xl">
            An editorial exploration of how U.S. news connects artificial
            intelligence to jobs, work, and employment—from the first ChatGPT
            headlines through today&apos;s labor-policy debates.
          </p>
          <Divider />
          <div className="space-y-4 font-serif text-lg text-ink-muted">
            <p>
              Four linked views—coverage over time, topic mix, narrative framing,
              and language co-occurrence—share one evidence panel so every chart
              points back to real headlines.
            </p>
          </div>
          <Link
            href="/explore"
            className="inline-block border border-ink px-6 py-3 font-sans text-sm tracking-wide text-ink transition hover:bg-ink hover:text-paper"
          >
            Enter the explorer
          </Link>
          <p className="font-sans text-xs text-ink-faint">
            2,884 headlines · title-only analysis · 2020–2026
          </p>
        </div>
      </main>
      <SiteFooter />
    </>
  );
}
