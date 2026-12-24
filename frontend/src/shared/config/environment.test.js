/**
 * The built-in defaults must be the shipped configuration.
 *
 * `.env` is not committed, so CI and a fresh clone build from the
 * defaults written into `environment.js` — not from the values a
 * developer has locally. When the two drift, the application a reviewer
 * sees is not the application that was validated. That is not
 * hypothetical: the brand primary default was left at the chart teal
 * #0D9488 (3.74:1 on white) while `.env` carried the validated #0F766E
 * (5.47:1), and every accessibility spec failed in CI on a colour that
 * passed on the author's machine.
 *
 * These tests read the source text rather than the imported module on
 * purpose: Vite loads `.env` for the test run too, so an imported value
 * would be the developer's, which is exactly what must not be asserted.
 *
 * `.env` git-এ নেই, তাই CI আর নতুন clone কোডে লেখা default দিয়েই build
 * হয়। default আর `.env.example` আলাদা হয়ে গেলে reviewer যে অ্যাপটা দেখেন
 * সেটা যাচাই করা অ্যাপ নয় — একবার ঠিক এই কারণেই CI-তে প্রতিটা
 * accessibility spec ফেল করেছিল।
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, it } from "vitest";

const here = dirname(fileURLToPath(import.meta.url));
const frontendRoot = resolve(here, "../../..");

const source = readFileSync(resolve(here, "environment.js"), "utf8");
const exampleText = readFileSync(resolve(frontendRoot, ".env.example"), "utf8");

/** Every `read("VITE_X", "default")` pair in the module, as written. */
const codeDefaults = Object.fromEntries(
  [...source.matchAll(/read\(\s*"(VITE_[A-Z0-9_]+)",\s*\n?\s*"([^"]*)"/g)].map(
    (m) => [m[1], m[2]]
  )
);

/** Every `VITE_X=value` line in `.env.example`, quotes stripped. */
const exampleValues = Object.fromEntries(
  exampleText
    .split("\n")
    .filter((line) => /^VITE_[A-Z0-9_]+=/.test(line))
    .map((line) => {
      const [key, ...rest] = line.split("=");
      return [
        key,
        rest
          .join("=")
          .trim()
          .replace(/^"(.*)"$/, "$1"),
      ];
    })
);

/** sRGB relative luminance, WCAG 2.x definition. */
function luminance(hex) {
  const channels = [0, 2, 4].map(
    (i) => parseInt(hex.replace("#", "").slice(i, i + 2), 16) / 255
  );
  const [r, g, b] = channels.map((c) =>
    c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** WCAG contrast ratio between two hex colours. */
function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

describe("built-in defaults", () => {
  it("parses a default for every string setting", () => {
    // A guard on the regex itself: if the module is refactored into a
    // shape this test cannot read, the test must fail loudly rather
    // than pass on an empty set.
    expect(Object.keys(codeDefaults).length).toBeGreaterThan(20);
    expect(Object.keys(exampleValues).length).toBeGreaterThan(40);
  });

  it("matches .env.example for every documented string setting", () => {
    const drifted = Object.entries(codeDefaults)
      .filter(([key]) => key in exampleValues)
      .filter(([key, value]) => exampleValues[key] !== value)
      .map(
        ([key, value]) =>
          `${key}: code "${value}" vs example "${exampleValues[key]}"`
      );

    expect(drifted).toEqual([]);
  });
});

describe("the default palette on a white surface", () => {
  // Colours that carry small text, or white text on themselves, are held
  // to WCAG AA for normal text. The chart series are deliberately not in
  // this list: a chart mark is a graphical object, held to 3:1.
  const textSafe = ["VITE_BRAND_PRIMARY", "VITE_BRAND_PRIMARY_HOVER"];

  for (const key of textSafe) {
    it(`${key} clears 4.5:1 against white`, () => {
      const value = codeDefaults[key];
      expect(value).toMatch(/^#[0-9A-Fa-f]{6}$/);
      expect(contrast(value, "#FFFFFF")).toBeGreaterThanOrEqual(4.5);
    });
  }
});
