/**
 * Applies the branding block to the document and to Ant Design.
 *
 * Two outputs from one source:
 *
 *   1. CSS custom properties on `:root`, which Tailwind's theme tokens
 *      reference. So `bg-brand` and `text-metric-good` resolve to the
 *      configured colours with no rebuild of the Tailwind config.
 *   2. An Ant Design `ConfigProvider` theme object.
 *
 * Both read the same `env.brand` values, which is what makes the promise
 * in the README true: change `VITE_BRAND_PRIMARY` and the entire UI —
 * buttons, tables, modals, charts, the favicon — follows.
 *
 * এক জায়গা থেকে দুই আউটপুট: CSS custom property (Tailwind-এর জন্য) আর
 * antd theme। তাই `.env`-এ রং বদলালে পুরো UI বদলে যায়।
 */
import { env } from "@/shared/config/environment";

/**
 * Write the brand tokens onto `:root` as CSS custom properties.
 *
 * Called once from `main.jsx`, before React renders, so the first paint
 * already has the right colours instead of flashing the fallbacks.
 *
 * @param {Document} [doc]
 * @returns {void}
 */
export function applyBrandTokens(doc = document) {
  const { brand, metric, found, status } = env;
  const tokens = {
    "--brand-primary": brand.primary,
    "--brand-primary-hover": brand.primaryHover,
    "--brand-accent": brand.accent,
    "--brand-radius": `${brand.radiusPx}px`,
    "--font-sans": brand.fontSans,
    "--font-mono": brand.fontMono,

    "--metric-poor": metric.poor,
    "--metric-fair": metric.fair,
    "--metric-good": metric.good,
    "--metric-excellent": metric.excellent,

    "--color-dense": found.dense,
    "--color-sparse": found.sparse,
    "--color-both": found.both,
    "--color-abstain": found.abstain,

    "--color-success": status.success,
    "--color-warning": status.warning,
    "--color-error": status.error,
    "--color-info": status.info,
  };

  const root = doc.documentElement;
  Object.entries(tokens).forEach(([name, value]) => {
    root.style.setProperty(name, value);
  });

  // Writing to the document IS this function's purpose; `doc` is the
  // injection point that makes it testable against a stub document.
  // eslint-disable-next-line no-param-reassign
  doc.title = brand.appLongName;
  applyFavicon(doc);
}

/**
 * Draw the favicon from the configured glyph and colour.
 *
 * An inline SVG data URI rather than a committed file, so the favicon
 * follows a rebrand without anyone having to open a graphics editor.
 *
 * @param {Document} [doc]
 * @returns {void}
 */
export function applyFavicon(doc = document) {
  const { logoGlyph, primary } = env.brand;
  const glyph = logoGlyph.slice(0, 2).toUpperCase();
  // Two characters need a smaller type size than one to fit the square.
  const fontSize = glyph.length > 1 ? 40 : 56;
  const svg = [
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">`,
    `<rect width="100" height="100" rx="22" fill="${primary}"/>`,
    `<text x="50" y="50" fill="#ffffff" font-family="${env.brand.fontSans}, system-ui, sans-serif"`,
    ` font-size="${fontSize}" font-weight="700" text-anchor="middle"`,
    ` dominant-baseline="central">${glyph}</text>`,
    `</svg>`,
  ].join("");

  let link = doc.querySelector("link[rel='icon']");
  if (!link) {
    link = doc.createElement("link");
    link.setAttribute("rel", "icon");
    doc.head.appendChild(link);
  }
  link.setAttribute("type", "image/svg+xml");
  link.setAttribute("href", `data:image/svg+xml,${encodeURIComponent(svg)}`);
}

/**
 * Build the Ant Design theme from the same brand values.
 *
 * Tokens only — no `.ant-*` class overrides anywhere in this codebase.
 * Overriding antd's internal classes breaks on every minor upgrade,
 * whereas the token API is the supported contract.
 *
 * @param {boolean} isDark
 * @returns {import("antd").ThemeConfig}
 */
export function buildAntdTheme(isDark) {
  const { brand, status } = env;
  return {
    token: {
      colorPrimary: brand.primary,
      colorLink: brand.primary,
      colorSuccess: status.success,
      colorWarning: status.warning,
      colorError: status.error,
      colorInfo: status.info,
      // Secondary text: antd's default #8c8c8c is 3.36:1 on white, which
      // fails AA for the 14px labels on every statistic card.
      colorTextDescription: isDark ? "#cbd5e1" : "#475569",
      // Description-list labels and other tertiary text: #8c8c8c is
      // 3.36:1 on white, which fails AA at 14px.
      colorTextTertiary: isDark ? "#cbd5e1" : "#475569",
      // Placeholder and empty-state text: #bfbfbf is 1.83:1 on white.
      colorTextDisabled: isDark ? "#94a3b8" : "#64748b",
      borderRadius: brand.radiusPx,
      fontFamily: `"${brand.fontSans}", system-ui, -apple-system, sans-serif`,
      fontSize: 14,
      wireframe: false,
    },
    components: {
      // Tables carry most of this application's information, so they are
      // tuned for density rather than for whitespace.
      Table: {
        headerBg: isDark ? "#1f2937" : "#f8fafc",
        headerSplitColor: "transparent",
        rowHoverBg: isDark ? "#1f2937" : "#f1f5f9",
        cellPaddingBlock: 10,
      },
      Card: { paddingLG: 20 },
      Layout: {
        bodyBg: isDark ? "#0f172a" : "#f8fafc",
        headerBg: isDark ? "#111827" : "#ffffff",
        siderBg: isDark ? "#111827" : "#ffffff",
      },
      Statistic: { contentFontSize: 28 },
      // The selected navigation item: antd tints the primary colour over
      // the sider background, which measured 2.58:1 for its label. A
      // solid tint with a darker label is both legible and unambiguous.
      //
      // নির্বাচিত menu item-এর contrast ছিল 2.58:1 — তাই আলাদা করে ঠিক
      // করা হয়েছে।
      Menu: isDark
        ? { itemSelectedBg: "#134e4a", itemSelectedColor: "#f0fdfa" }
        : { itemSelectedBg: "#ccfbf1", itemSelectedColor: "#115e59" },
    },
  };
}
