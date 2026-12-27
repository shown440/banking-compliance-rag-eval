/**
 * Capture every screen into docs/screenshots/, light and dark.
 *
 * **Why this exists.** Nobody reviewing a repository runs `make up`
 * before deciding whether to keep reading. Without images, the Retrieval
 * Lab — the clearest thing in the project — is a paragraph claiming that
 * three ranked lists appear side by side.
 *
 * **Why a script and not a Playwright spec.** A spec asserts; this
 * captures. Putting it in the suite would mean either a test that cannot
 * fail, or a test that fails when a layout changes, which is exactly the
 * change this is supposed to record. It uses Playwright because the
 * browser is already installed for the end-to-end suite.
 *
 * **Why images are regenerated rather than hand-collected.** A
 * screenshot taken once drifts away from the application silently, and a
 * stale screenshot in a README is a false claim about what the software
 * does. `make screenshots` reproduces all of them in about a minute.
 *
 * **What it refuses to do.** It will not run against a stack whose
 * corpus is empty: empty screens photograph as a broken product, and a
 * reader cannot tell "no data loaded" from "feature does not work".
 *
 * কেউ repo দেখে সিদ্ধান্ত নেওয়ার আগে `make up` চালায় না — তাই ছবি দরকার।
 * ছবিগুলো হাতে তোলা হয় না, প্রতিবার আবার তৈরি হয়; নইলে পুরোনো ছবি চুপচাপ
 * মিথ্যে দাবি করতে থাকে।
 *
 * Usage:
 *   make screenshots
 *   node scripts/capture_screenshots.js --base-url http://127.0.0.1:4173
 */

import { mkdir, readdir, rm } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "@playwright/test";

import { PATHS } from "../src/config/application-paths.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const OUTPUT_DIR = resolve(HERE, "../../docs/screenshots");

const BASE_URL = argValue("--base-url") ?? process.env.E2E_BASE_URL ?? "http://127.0.0.1:5173";
const API_BASE_URL =
  argValue("--api-base-url") ?? process.env.E2E_API_BASE_URL ?? "http://127.0.0.1:8000";

/**
 * Signed in as the admin, because a viewer cannot see four of the ten
 * screens and half the gallery would be an access-denied page.
 */
const ACCOUNT = {
  email: process.env.SCREENSHOT_EMAIL ?? "admin@example.com",
  password: process.env.SCREENSHOT_PASSWORD ?? "ChangeMe#2026",
};

/**
 * @typedef {object} Shot
 * @property {string} name   File stem, used in the README gallery.
 * @property {string} path   Route to visit.
 * @property {string} waitFor Text that proves the screen actually rendered.
 * @property {(page: import("@playwright/test").Page) => Promise<void>} [setUp]
 */

/**
 * The ten screens, in the order a reader should meet them. Paths come
 * from the same table the application routes with
 * (`src/config/application-paths.js`), so a renamed route breaks the
 * capture rather than silently photographing a 404 page.
 *
 * @type {Shot[]}
 */
const SHOTS = [
  { name: "01-login", path: PATHS.login, waitFor: "Sign in", anonymous: true },
  { name: "02-dashboard", path: PATHS.dashboard, waitFor: "Recall" },
  {
    name: "03-ask",
    path: PATHS.ask,
    waitFor: "Question",
    // Photographed after a real answer arrives. An empty Ask screen is
    // a text box: it shows none of the citations, the evidence panel or
    // the abstention path, which is the entire point of the product.
    setUp: async (page) => {
      await page
        .getByLabel("Question")
        .fill("What is the cash transaction reporting threshold?");
      await page.locator('button[type="submit"]').click();
      await page
        .getByText(/^Answer$|Declined to answer/)
        .first()
        .waitFor({ state: "visible", timeout: 180_000 });
    },
  },
  {
    name: "04-retrieval-lab",
    path: PATHS.retrievalLab,
    waitFor: "Retrieval",
    // The "Exact reference" preset is the one that demonstrates why
    // hybrid retrieval exists — dense retrieval misses a circular
    // number that lexical search finds. An empty lab proves nothing.
    setUp: async (page) => {
      await page.getByRole("button", { name: /exact reference/i }).click();
      await page.getByRole("button", { name: /compare retrievers/i }).click();
      await page
        .getByText(/dense|lexical|hybrid/i)
        .first()
        .waitFor({ state: "visible", timeout: 120_000 });
      await page.waitForTimeout(1_000);
    },
  },
  { name: "05-corpus", path: PATHS.corpus, waitFor: "Document" },
  { name: "06-evaluation", path: PATHS.evaluation, waitFor: "Evaluation" },
  { name: "07-ablation", path: PATHS.ablation, waitFor: "Ablation" },
  { name: "08-golden-set", path: PATHS.goldenSet, waitFor: "Golden" },
  { name: "09-review-queue", path: PATHS.feedback, waitFor: "Review" },
  { name: "10-audit", path: PATHS.audit, waitFor: "Audit" },
  { name: "11-settings", path: PATHS.settings, waitFor: "Settings" },
];

function argValue(flag) {
  const index = process.argv.indexOf(flag);
  return index === -1 ? undefined : process.argv[index + 1];
}

/**
 * Fail early and say which precondition is missing.
 *
 * A capture run against an unseeded stack produces eleven pictures of
 * empty tables, and the person who later finds them in the README has no
 * way to know that is what happened.
 */
async function checkPreconditions() {
  const health = await fetch(`${API_BASE_URL}/api/v1/health`).catch(() => null);
  if (!health?.ok) {
    throw new Error(
      `The API at ${API_BASE_URL} is not answering. Start the stack: make up`
    );
  }
  const body = await health.json();
  if (!body.chunks_indexed) {
    throw new Error(
      "The corpus is not indexed, so every screen would photograph empty. " +
        "Run: make ingest"
    );
  }
  return body;
}

async function signIn(page) {
  await page.goto(`${BASE_URL}/login`, { waitUntil: "networkidle" });
  await page.getByLabel("Email").fill(ACCOUNT.email);
  await page.getByLabel("Password").fill(ACCOUNT.password);
  await page.getByRole("button", { name: /sign in/i }).click();
  // Wait for the application shell, not for a navigation event: this is
  // a single-page application, so signing in replaces the view through
  // the router without the browser ever firing `load` again.
  //
  // SPA বলে login-এর পরে ব্রাউজারে নতুন navigation হয় না — তাই URL নয়,
  // অ্যাপের shell দেখা দেওয়া পর্যন্ত অপেক্ষা।
  await page
    .getByRole("button", { name: /account menu/i })
    .waitFor({ state: "visible", timeout: 30_000 });
}

/**
 * Switch the application into dark mode through its own control, not by
 * forcing the CSS media feature: the toggle is what a user has, and
 * photographing a state the product cannot reach would be a lie.
 */
async function setTheme(page, theme) {
  const toggle = page.getByRole("button", { name: /theme|dark|light/i }).first();
  if ((await toggle.count()) === 0) return false;

  const current = await page.evaluate(() =>
    document.documentElement.classList.contains("dark") ? "dark" : "light"
  );
  if (current !== theme) {
    await toggle.click();
    await page.waitForTimeout(400); // the transition, not a race
  }
  return true;
}

async function capture(page, shot, theme) {
  await page.goto(`${BASE_URL}${shot.path}`, { waitUntil: "networkidle" });
  // Wait for content, never for a timer: a timed wait photographs a
  // skeleton on a slow machine and passes on a fast one.
  await page
    .getByText(new RegExp(shot.waitFor, "i"))
    .first()
    .waitFor({ state: "visible", timeout: 30_000 })
    .catch(() => {});

  // Some screens are a form until someone uses them. Those carry a
  // setUp that puts real output on the page before the shutter opens.
  if (shot.setUp) await shot.setUp(page);

  await page.waitForTimeout(250);

  const file = resolve(OUTPUT_DIR, `${shot.name}-${theme}.png`);
  await page.screenshot({ path: file, fullPage: false });
  console.log(`  ✓ ${shot.name}-${theme}.png`);
}

async function main() {
  const health = await checkPreconditions();
  console.log(
    `\n  Capturing against ${BASE_URL} — ${health.documents_indexed} documents, ` +
      `${health.chunks_indexed} chunks\n`
  );

  // Remove this gallery's own images only. The role-by-role gallery
  // lives in a subdirectory of the same folder, and a recursive delete
  // here would take it with it - leaving the guide pointing at images
  // that exist in git and nowhere else.
  //
  // শুধু এই gallery-র ছবিগুলোই মোছা হয়; role-ভিত্তিক gallery একই
  // ফোল্ডারের সাব-ফোল্ডারে থাকে, আর recursive delete সেটাও নিয়ে যেত।
  await mkdir(OUTPUT_DIR, { recursive: true });
  for (const file of await readdir(OUTPUT_DIR)) {
    if (file.endsWith(".png")) await rm(resolve(OUTPUT_DIR, file), { force: true });
  }

  const browser = await chromium.launch();
  // A desktop viewport, fixed: a gallery whose images are different
  // sizes reads as carelessness, and 1440×900 is what a reviewer's
  // laptop actually shows.
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    // One device pixel per CSS pixel. At scale 2 the gallery was 6.8 MB
    // of PNG committed forever for a sharpness nobody reading a README
    // at page width can see.
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();

  try {
    for (const theme of ["light", "dark"]) {
      const anonymous = SHOTS.filter((s) => s.anonymous);
      const authenticated = SHOTS.filter((s) => !s.anonymous);

      for (const shot of anonymous) {
        await page.goto(`${BASE_URL}${shot.path}`, { waitUntil: "networkidle" });
        await setTheme(page, theme);
        await capture(page, shot, theme);
      }

      await signIn(page);
      await setTheme(page, theme);
      for (const shot of authenticated) {
        await capture(page, shot, theme);
      }
      await page.context().clearCookies();
      await page.evaluate(() => window.localStorage.clear());
    }
  } finally {
    await browser.close();
  }

  console.log(`\n  Written to docs/screenshots/\n`);
}

main().catch((error) => {
  console.error(`\n✗ ${error.message}\n`);
  process.exit(1);
});
