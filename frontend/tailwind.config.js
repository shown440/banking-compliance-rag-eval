/**
 * Tailwind configuration.
 *
 * Every colour and radius is a CSS custom property, never a literal. The
 * properties are written onto `:root` at runtime from `VITE_BRAND_*`
 * values, which is what makes rebranding a `.env` edit rather than a
 * search-and-replace through the stylesheets.
 *
 * Tailwind handles layout and spacing; Ant Design handles interactive
 * components. Keeping that boundary means the two never fight over the
 * same element.
 */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        brand: {
          DEFAULT: "var(--brand-primary)",
          hover: "var(--brand-primary-hover)",
          accent: "var(--brand-accent)",
        },
        metric: {
          poor: "var(--metric-poor)",
          fair: "var(--metric-fair)",
          good: "var(--metric-good)",
          excellent: "var(--metric-excellent)",
        },
        // Retrieval provenance — which retriever found a passage. This is
        // the Retrieval Lab's central idea, so it gets first-class tokens.
        found: {
          dense: "var(--color-dense)",
          sparse: "var(--color-sparse)",
          both: "var(--color-both)",
          abstain: "var(--color-abstain)",
        },
        state: {
          success: "var(--color-success)",
          warning: "var(--color-warning)",
          error: "var(--color-error)",
          info: "var(--color-info)",
        },
        ink: "var(--text-ink)",
        slate: "var(--text-slate)",
        soft: "var(--bg-soft)",
        line: "var(--border-line)",
      },
      borderRadius: {
        brand: "var(--brand-radius)",
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      boxShadow: {
        soft: "0 1px 2px rgb(0 0 0 / 0.04), 0 4px 12px rgb(0 0 0 / 0.06)",
      },
    },
  },
  plugins: [],
};
