import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        paper: {
          DEFAULT: "#FAF8F5",
          muted: "#F3F1EC",
        },
        ink: {
          DEFAULT: "#1C1917",
          muted: "#6B6560",
          faint: "#9C958E",
        },
        line: {
          DEFAULT: "#E6E2DB",
          strong: "#D4CFC6",
        },
        accent: {
          DEFAULT: "#8B7355",
          soft: "#C4B5A0",
        },
        viz: {
          ai: "#6B7B8C",
          work: "#8B7355",
          overlap: "#5C6B5A",
        },
        frame: {
          jobloss: "#EDE8E4",
          industry: "#E8EBEF",
          skills: "#E9EDE8",
          hiring: "#EDEAE4",
          future: "#E8EAED",
          other: "#EFEFEC",
        },
      },
      fontFamily: {
        serif: ["var(--font-newsreader)", "Georgia", "serif"],
        sans: ["var(--font-instrument)", "system-ui", "sans-serif"],
      },
      fontSize: {
        display: ["3rem", { lineHeight: "1.1", letterSpacing: "-0.02em" }],
        "story-title": ["2.25rem", { lineHeight: "1.15", letterSpacing: "-0.02em" }],
        "section-title": ["1.75rem", { lineHeight: "1.2", letterSpacing: "-0.01em" }],
      },
      maxWidth: {
        editorial: "72rem",
        evidence: "24rem",
      },
    },
  },
  plugins: [],
};

export default config;
