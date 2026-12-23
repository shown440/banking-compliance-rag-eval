/**
 * Chart design tokens.
 *
 * The categorical triple below was **validated, not chosen by eye**. It
 * passes all six checks of `scripts/validate_palette.js` against both
 * this application's light surface and its dark surface:
 *
 *   lightness band        0.600, 0.558, 0.666 inside [0.45, 0.72] (light)
 *   chroma floor          0.104, 0.252, 0.157, all >= 0.1
 *   CVD separation        worst adjacent pair ΔE 14.5 deutan / 17.1 tritan
 *   normal-vision floor   closest pair (teal/amber) ΔE 24.3
 *   contrast vs surface   3.74 / 5.38 / 3.19 on white; 4.77 / 3.32 / 5.60
 *                         on #0f172a — all >= 3:1, WCAG 1.4.11
 *
 * Substituting the brand indigo (#6366F1) for the violet also passes, but
 * its deutan separation against the teal drops to ΔE 11.5 against 14.5.
 * Violet is kept for that margin — which is why the chart palette is not
 * simply the three brand colours.
 *
 * Note that #0D9488 stays the first chart series even though the brand
 * primary moved to #0F766E: a chart mark is a graphical object held to
 * 3:1, while the brand colour carries white text and is held to 4.5:1.
 *
 * এই তিনটা রং চোখে দেখে বাছা হয়নি — validator চালিয়ে যাচাই করা হয়েছে।
 * brand indigo দিলেও পাশ করে, কিন্তু deutan দূরত্ব 14.5 থেকে 11.5-এ নামে,
 * তাই violet-ই রাখা হয়েছে।
 *
 * Re-validate after any change:
 *   node scripts/validate_palette.js "#0D9488,#9333EA,#D97706" --mode light
 *   node scripts/validate_palette.js "#0D9488,#9333EA,#D97706" --mode dark --surface "#0f172a"
 */

/**
 * Categorical hues, in FIXED order. Never cycled, never generated.
 *
 * A series keeps its hue by identity, not by rank — so filtering the
 * chart must not repaint the survivors.
 */
export const CATEGORICAL = Object.freeze([
  "#0D9488", // teal — brand primary
  "#9333EA", // violet
  "#D97706", // amber
]);

/** Single hue for a one-series magnitude chart (sequential job). */
export const SEQUENTIAL_HUE = "#0D9488";

/**
 * Lightness steps of the sequential hue, light to dark.
 *
 * Used when a single-series bar chart encodes magnitude by depth rather
 * than by length alone. Monotonic in lightness by construction, which is
 * the requirement for a sequential ramp.
 */
export const SEQUENTIAL_STEPS = Object.freeze([
  "#CCFBF1",
  "#99F6E4",
  "#5EEAD4",
  "#2DD4BF",
  "#14B8A6",
  "#0D9488",
  "#0F766E",
]);

/** De-emphasis grey, for the "one series is the point" emphasis form. */
export const MUTED = "#94A3B8";

/** Recessive grid and axis colours, per mode. */
export const AXIS = Object.freeze({
  light: { grid: "#E2E8F0", text: "#64748B", line: "#CBD5E1" },
  dark: { grid: "#334155", text: "#94A3B8", line: "#475569" },
});

/** Mark geometry, from the mark specs. */
export const MARK = Object.freeze({
  /** 4px rounded data-end, anchored to the baseline. */
  barRadius: 4,
  /** Thin marks: bars stay slim rather than filling their band. */
  barMaxSize: 18,
  /** 2px surface gap between adjacent fills. */
  barGap: 2,
  /** Gap between category groups, as a share of band width. */
  barCategoryGap: "28%",
  /** 2px lines. */
  strokeWidth: 2,
  /** Markers at least 8px. */
  dotRadius: 4,
});

/**
 * Tooltip styling, matched to the active theme.
 *
 * @param {boolean} isDark
 * @returns {Object}
 */
export function tooltipStyle(isDark) {
  return {
    contentStyle: {
      background: isDark ? "#1F2937" : "#FFFFFF",
      border: `1px solid ${isDark ? AXIS.dark.line : AXIS.light.line}`,
      borderRadius: 8,
      fontSize: 12,
      boxShadow: "0 4px 12px rgb(0 0 0 / 0.1)",
    },
    labelStyle: {
      color: isDark ? "#F1F5F9" : "#0F172A",
      fontWeight: 600,
      marginBottom: 4,
    },
    itemStyle: { padding: "1px 0" },
  };
}
