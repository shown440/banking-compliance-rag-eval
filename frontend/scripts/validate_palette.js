#!/usr/bin/env node
/**
 * Palette validator — the six checks the chart palette is held to.
 *
 * `shared/charts/chart-tokens.js` documents its palette as "validated,
 * not chosen by eye" and cites ΔE figures. This script is what produces
 * those figures, so the claim can be re-run by anyone reading the repo
 * rather than taken on trust.
 *
 * Usage:
 *   node scripts/validate_palette.js "#0F766E,#9333EA,#D97706" --mode light
 *   node scripts/validate_palette.js "#0F766E,#9333EA,#D97706" --mode dark --surface "#0f172a"
 *
 * Exits non-zero when a check fails, so CI can gate on it.
 *
 * এই script-টাই chart palette-এর ছয়টা যাচাই চালায় — তাই "validator দিয়ে
 * যাচাই করা হয়েছে" কথাটা যে কেউ নিজে চালিয়ে মিলিয়ে নিতে পারে।
 *
 * No dependencies on purpose: a validator that needs an install is a
 * validator nobody re-runs.
 */

/* ── Colour space conversions ──────────────────────────────────────── */

/** @param {string} hex @returns {[number, number, number]} 0–1 sRGB */
function parseHex(hex) {
  const value = hex.trim().replace(/^#/, "");
  if (!/^[0-9a-fA-F]{6}$/.test(value)) {
    throw new Error(`Not a 6-digit hex colour: ${hex}`);
  }
  return [0, 2, 4].map((i) => parseInt(value.slice(i, i + 2), 16) / 255);
}

/** sRGB (0–1, gamma encoded) → linear light. */
const toLinear = (c) =>
  c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;

/** Relative luminance, WCAG 2.x definition. */
function luminance(rgb) {
  const [r, g, b] = rgb.map(toLinear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio between two sRGB triples. */
function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

/**
 * sRGB → OKLab. Ottosson's matrices; the perceptual space the lightness
 * band, the chroma floor and every ΔE below are measured in.
 */
function toOklab(rgb) {
  const [r, g, b] = rgb.map(toLinear);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [
    0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
    1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
    0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
  ];
}

/** OKLab → OKLCH (lightness, chroma, hue°). */
function toOklch(rgb) {
  const [L, a, b] = toOklab(rgb);
  return { L, C: Math.hypot(a, b), h: (Math.atan2(b, a) * 180) / Math.PI };
}

/** Euclidean distance in OKLab, scaled ×100 to read like a ΔE. */
function deltaE(x, y) {
  const p = toOklab(x);
  const q = toOklab(y);
  return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]) * 100;
}

/* ── Colour-vision deficiency simulation ───────────────────────────── */

/**
 * Brettel/Viénot-style simulation in linear sRGB.
 *
 * Severity is fixed at 1.0 — the worst case. A palette that separates for
 * a dichromat separates for everyone milder, so simulating a partial
 * deficiency would only flatter the palette.
 */
const CVD_MATRIX = {
  deutan: [
    [0.625, 0.375, 0.0],
    [0.7, 0.3, 0.0],
    [0.0, 0.3, 0.7],
  ],
  protan: [
    [0.1735, 0.8265, 0.0],
    [0.1507, 0.8493, 0.0],
    [0.0, 0.5234, 0.4766],
  ],
  tritan: [
    [0.95, 0.05, 0.0],
    [0.0, 0.4333, 0.5667],
    [0.0, 0.475, 0.525],
  ],
};

const fromLinear = (c) =>
  c <= 0.0031308 ? 12.92 * c : 1.055 * Math.max(c, 0) ** (1 / 2.4) - 0.055;

/** @param {[number,number,number]} rgb @param {"deutan"|"protan"|"tritan"} kind */
function simulate(rgb, kind) {
  const linear = rgb.map(toLinear);
  const m = CVD_MATRIX[kind];
  return m
    .map((row) => row[0] * linear[0] + row[1] * linear[1] + row[2] * linear[2])
    .map((c) => Math.min(1, Math.max(0, fromLinear(c))));
}

/* ── The six checks ────────────────────────────────────────────────── */

/** Thresholds, stated once. Changing one is a design decision, not a tweak. */
const LIMITS = {
  lightnessBand: { light: [0.45, 0.72], dark: [0.55, 0.85] },
  chromaFloor: 0.1,
  cvdFloor: 8, // below this, hue alone cannot carry the series identity
  normalFloor: 15,
  contrastFloor: 3, // WCAG 1.4.11 for a graphical object
};

/** @param {string[]} hexes @param {"light"|"dark"} mode @param {string} surface */
function validate(hexes, mode, surface) {
  const colours = hexes.map(parseHex);
  const surfaceRgb = parseHex(surface);
  const band = LIMITS.lightnessBand[mode];
  const results = [];

  const lightness = colours.map((c) => toOklch(c).L);
  results.push({
    name: "lightness band",
    pass: lightness.every((L) => L >= band[0] && L <= band[1]),
    detail: `${lightness.map((L) => L.toFixed(3)).join(", ")} against [${band.join(", ")}]`,
  });

  const chroma = colours.map((c) => toOklch(c).C);
  results.push({
    name: "chroma floor",
    pass: chroma.every((C) => C >= LIMITS.chromaFloor),
    detail: `${chroma.map((C) => C.toFixed(3)).join(", ")} against >= ${LIMITS.chromaFloor}`,
  });

  for (const kind of /** @type {const} */ (["deutan", "tritan"])) {
    let worst = Infinity;
    let pair = "";
    for (let i = 0; i < colours.length; i += 1) {
      for (let j = i + 1; j < colours.length; j += 1) {
        const d = deltaE(
          simulate(colours[i], kind),
          simulate(colours[j], kind)
        );
        if (d < worst) {
          worst = d;
          pair = `${hexes[i]} vs ${hexes[j]}`;
        }
      }
    }
    results.push({
      name: `CVD separation (${kind})`,
      pass: worst >= LIMITS.cvdFloor,
      detail: `worst pair ${pair} ΔE ${worst.toFixed(1)} against >= ${LIMITS.cvdFloor}`,
    });
  }

  let worstNormal = Infinity;
  let normalPair = "";
  for (let i = 0; i < colours.length; i += 1) {
    for (let j = i + 1; j < colours.length; j += 1) {
      const d = deltaE(colours[i], colours[j]);
      if (d < worstNormal) {
        worstNormal = d;
        normalPair = `${hexes[i]} vs ${hexes[j]}`;
      }
    }
  }
  results.push({
    name: "normal-vision floor",
    pass: worstNormal >= LIMITS.normalFloor,
    detail: `worst pair ${normalPair} ΔE ${worstNormal.toFixed(1)} against >= ${LIMITS.normalFloor}`,
  });

  const ratios = colours.map((c) => contrast(c, surfaceRgb));
  results.push({
    name: `contrast vs ${surface}`,
    pass: ratios.every((r) => r >= LIMITS.contrastFloor),
    detail: `${ratios.map((r) => r.toFixed(2)).join(", ")} against >= ${LIMITS.contrastFloor}:1`,
  });

  return results;
}

/* ── CLI ───────────────────────────────────────────────────────────── */

function main(argv) {
  const [list, ...rest] = argv;
  if (!list) {
    console.error(
      'Usage: node scripts/validate_palette.js "#0F766E,#9333EA,#D97706" --mode light'
    );
    return 2;
  }
  const flag = (name, fallback) => {
    const at = rest.indexOf(`--${name}`);
    return at === -1 ? fallback : rest[at + 1];
  };
  const mode = flag("mode", "light");
  if (mode !== "light" && mode !== "dark") {
    console.error(`--mode must be light or dark, got ${mode}`);
    return 2;
  }
  const surface = flag("surface", mode === "dark" ? "#0f172a" : "#ffffff");
  const hexes = list
    .split(",")
    .map((h) => h.trim())
    .filter(Boolean);

  const results = validate(hexes, mode, surface);
  const width = Math.max(...results.map((r) => r.name.length));
  for (const r of results) {
    console.log(
      `${r.pass ? "PASS" : "FAIL"}  ${r.name.padEnd(width)}  ${r.detail}`
    );
  }
  const failed = results.filter((r) => !r.pass).length;
  console.log(
    failed === 0
      ? `\nAll ${results.length} checks pass (${mode} mode, surface ${surface}).`
      : `\n${failed} of ${results.length} checks FAILED (${mode} mode, surface ${surface}).`
  );
  return failed === 0 ? 0 : 1;
}

process.exitCode = main(process.argv.slice(2));
