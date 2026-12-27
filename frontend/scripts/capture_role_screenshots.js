/**
 * Capture every screen's controls, role by role, with numbered markers.
 *
 * **Why this exists.** §6.2 of the engineering guide answers "who can
 * call which endpoint". It does not answer the question a person
 * actually has in front of the product: *on this screen, which buttons
 * are mine?* Hiding a control is not the same as refusing a request, and
 * a reader cannot tell the two apart from a permission matrix alone.
 *
 * **Why the inventory is read from the live DOM rather than written by
 * hand.** A hand-written list of controls is a claim about the UI that
 * nothing checks; it drifts the first time a button is renamed. This
 * enumerates what each role can actually see and reach, so the table in
 * the guide is a recording, not a description.
 *
 * **Why images only where the roles differ.** Four roles ร eleven
 * screens is forty-four pictures, and on most screens the lower roles
 * see exactly what the admin sees. Committing identical images twice
 * over says nothing and costs repository weight, so the capture is: the
 * admin on every screen, plus the lowest role whose control set is
 * genuinely smaller on the screens where that happens.
 *
 * **What it refuses to do.** It will not run against an unseeded stack,
 * and it will not write a screenshot for a role whose visible control
 * set is identical to the admin's — a duplicate picture in a document is
 * a false suggestion that something differs.
 *
 * এই স্ক্রিপ্ট প্রতিটা স্ক্রিনে চারটে role দিয়ে লগ-ইন করে দেখে, আর যে
 * নিয়ন্ত্রণগুলো সেই role সত্যিকারভাবে দেখতে ও ছুঁতে পারে তাদের তালিকা
 * করে। তালিকাটা হাতে লেখা হয় না, চলন্ত অ্যাপ থেকে পড়া হয় — হাতে লেখা
 * তালিকা প্রথম রিনেমের পরেই মিথ্যে হয়ে যায়।
 *
 * Usage:
 *   make screenshots-roles
 *   node scripts/capture_role_screenshots.js \
 *     --base-url http://localhost:5273 --api-base-url http://localhost:8100
 */

import { mkdir, writeFile } from "node:fs/promises";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

import { chromium } from "@playwright/test";

import { PATHS } from "../src/config/application-paths.js";

const HERE = dirname(fileURLToPath(import.meta.url));
const OUTPUT_DIR = resolve(HERE, "../../docs/screenshots/roles");

const BASE_URL = argValue("--base-url") ?? process.env.E2E_BASE_URL ?? "http://127.0.0.1:5173";
const API_BASE_URL =
  argValue("--api-base-url") ?? process.env.E2E_API_BASE_URL ?? "http://127.0.0.1:8000";

/**
 * The four demo accounts, highest rank first. The password comes from the
 * environment so a real deployment's credentials never reach a script in
 * the repository.
 */
const ROLES = [
  // The admin goes first on purpose: every other role's control set is
  // compared against the admin's, so the admin's must already be known.
  // admin আগে, কারণ বাকি role-এর নিয়ন্ত্রণ-তালিকা admin-এর সাথে মিলিয়ে দেখা হয়।
  { role: "admin", email: process.env.DEMO_ADMIN_EMAIL ?? "admin@example.com" },
  { role: "reviewer", email: process.env.DEMO_REVIEWER_EMAIL ?? "reviewer@example.com" },
  { role: "analyst", email: process.env.DEMO_ANALYST_EMAIL ?? "analyst@example.com" },
  { role: "viewer", email: process.env.DEMO_VIEWER_EMAIL ?? "viewer@example.com" },
];
const PASSWORD = process.env.DEMO_PASSWORD ?? process.env.SCREENSHOT_PASSWORD;

/**
 * The screens, in the order the guide introduces them. `minimumRole` is
 * the role below which the route itself is refused, which is why the
 * walk starts at that role rather than at `viewer` for every screen.
 *
 * @type {Array<{name: string, path: string, minimumRole: string, waitFor: string, setUp?: Function}>}
 */
const SCREENS = [
  {
    name: "dashboard",
    path: PATHS.dashboard,
    minimumRole: "viewer",
    waitFor: "Recall",
    // Captured for every role, because this is where the sidebar is
    // photographed: the menu a role is given is the first thing the
    // product tells them about their permissions.
    //
    // প্রতিটা role-এর জন্য তোলা হয়, কারণ sidebar-টা এখানেই দেখা যায় —
    // কোন মেনু কে পায়, সেটাই role সম্পর্কে অ্যাপের প্রথম বক্তব্য।
    everyRole: true,
  },
  {
    name: "ask",
    path: PATHS.ask,
    minimumRole: "viewer",
    waitFor: "Question",
    // An empty Ask screen is a text box: the citation list, the evidence
    // panel and the feedback control only exist once an answer has
    // arrived, and those are the controls worth documenting.
    setUp: async (page) => {
      await page
        .getByLabel("Question")
        .fill("What is the cash transaction reporting threshold?");
      await page.locator('button[type="submit"]').click();
      await page
        .getByText(/^Answer$|Declined to answer/)
        .first()
        .waitFor({ state: "visible", timeout: 240_000 });
    },
  },
  {
    name: "retrieval-lab",
    path: PATHS.retrievalLab,
    minimumRole: "viewer",
    waitFor: "Retrieval",
    setUp: async (page) => {
      await page.getByRole("button", { name: /exact reference/i }).click();
      await page.getByRole("button", { name: /compare retrievers/i }).click();
      await page
        .getByText(/dense|lexical|hybrid/i)
        .first()
        .waitFor({ state: "visible", timeout: 120_000 });
    },
  },
  { name: "corpus", path: PATHS.corpus, minimumRole: "viewer", waitFor: "Document" },
  { name: "golden-set", path: PATHS.goldenSet, minimumRole: "viewer", waitFor: "Golden" },
  { name: "evaluation", path: PATHS.evaluation, minimumRole: "viewer", waitFor: "Evaluation" },
  { name: "ablation", path: PATHS.ablation, minimumRole: "viewer", waitFor: "Ablation" },
  {
    name: "review-queue",
    path: PATHS.feedback,
    minimumRole: "reviewer",
    waitFor: "Review",
    // Nothing is clicked here on purpose: promote and dismiss sit in
    // the row itself, and clicking the row's copy button raises a
    // clipboard toast that would be photographed as if it were part of
    // the screen.
    //
    // এখানে কিছুতে ক্লিক করা হয় না — promote/dismiss সারিতেই আছে, আর
    // কপি বোতামে ক্লিক করলে clipboard-এর বার্তা ছবিতে ঢুকে যেত।
  },
  { name: "audit", path: PATHS.audit, minimumRole: "admin", waitFor: "Audit" },
  { name: "settings", path: PATHS.settings, minimumRole: "viewer", waitFor: "Settings" },
];

const RANK = { viewer: 1, analyst: 2, reviewer: 3, admin: 4 };

function argValue(flag) {
  const index = process.argv.indexOf(flag);
  return index === -1 ? undefined : process.argv[index + 1];
}

/**
 * Fail early and name the missing precondition: a capture against an
 * unseeded stack photographs empty tables, and nobody finding those
 * images later can tell that is what happened.
 */
async function checkPreconditions() {
  const health = await fetch(`${API_BASE_URL}/api/v1/health`).catch(() => null);
  if (!health?.ok) {
    throw new Error(`The API at ${API_BASE_URL} is not answering. Start the stack: make up`);
  }
  const body = await health.json();
  if (!body.chunks_indexed) {
    throw new Error("The corpus is not indexed, so every screen would photograph empty: make ingest");
  }
  if (!PASSWORD) {
    throw new Error(
      "Set DEMO_PASSWORD to the bootstrap password. It is deliberately not defaulted here, " +
        "so this script cannot carry a credential."
    );
  }
  return body;
}

async function signIn(page, email) {
  await page.goto(`${BASE_URL}/login`, { waitUntil: "networkidle" });
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: /sign in/i }).click();
  // Wait for the shell, not for a navigation: signing in swaps the view
  // through the router, so the browser never fires `load` again.
  await page.getByRole("button", { name: /account menu/i }).waitFor({ timeout: 30_000 });
}

/**
 * Every control a signed-in person can see and reach on this screen, in
 * reading order, with the region it sits in.
 *
 * Nested interactive elements are collapsed to the outermost one - an
 * antd `Switch` is a button containing a span, and counting both would
 * number the same control twice.
 */
async function inventory(page) {
  return page.evaluate(() => {
    // Anything a person can click or type into. `a` without `href` is
    // included because Ant Design renders a text link that way, and the
    // promote and dismiss actions - the two controls that define the
    // reviewer role - are exactly that.
    //
    // href ছাড়া `a`-ও ধরা হয়, কারণ antd টেক্সট-লিংক ওভাবেই আঁকে — আর
    // promote/dismiss, অর্থাৎ reviewer role-এর মূল দুটো বোতাম, ওরকমই।
    const SELECTOR = [
      "button",
      "a",
      '[role="button"]',
      // The sidebar is an Ant Design Menu: its entries are list items
      // with role="menuitem", not links, so a selector built around
      // anchors would photograph a menu and list none of it - and which
      // entries a role can see is the whole question here.
      //
      // sidebar একটা antd Menu — তার এন্ট্রিগুলো লিংক নয়, role="menuitem"
      // সহ list item; আর কোন role কোন এন্ট্রি দেখে সেটাই এখানে মূল প্রশ্ন।
      '[role="menuitem"]',
      '[role="switch"]',
      '[role="tab"]',
      '[role="radio"]',
      "label.ant-radio-button-wrapper",
      "input:not([type=hidden])",
      "textarea",
      ".ant-select-selector",
    ].join(",");

    /**
     * Ant Design hides the real radio input and paints its label, so the
     * input measures zero. Measure the thing a person can actually see.
     *
     * antd আসল radio input লুকিয়ে label আঁকে, তাই input-এর মাপ শূন্য —
     * মাপা হয় যেটা চোখে দেখা যায় সেটাই।
     */
    const visibleBox = (element) => {
      const own = element.getBoundingClientRect();
      if (own.width >= 4 && own.height >= 4) return own;
      const painted = element.closest("label, .ant-radio-button-wrapper, .ant-switch");
      return painted ? painted.getBoundingClientRect() : own;
    };

    const name = (element) => {
      const aria = element.getAttribute("aria-label");
      if (aria) return aria.trim();
      const labelled = element.getAttribute("aria-labelledby");
      if (labelled) {
        const target = document.getElementById(labelled);
        if (target?.innerText) return target.innerText.trim();
      }
      const text = (element.innerText || "").replace(/\s+/g, " ").trim();
      if (text) return text.slice(0, 60);
      const placeholder = element.getAttribute("placeholder");
      if (placeholder) return `[${placeholder.slice(0, 40)}]`;
      const id = element.getAttribute("id");
      if (id) {
        const label = document.querySelector(`label[for="${CSS.escape(id)}"]`);
        if (label?.innerText) return label.innerText.replace(/\s+/g, " ").trim();
      }
      return "";
    };

    const region = (element) => {
      if (element.closest("aside")) return "sidebar";
      if (element.closest("header")) return "header";
      if (element.closest(".ant-modal, .ant-drawer")) return "dialog";
      if (element.closest("tbody tr")) return "table row";
      return "page";
    };

    /**
     * A control inside a table row is named by its column, not by the
     * data in it: twenty rows carry twenty different document titles,
     * and listing those would describe the corpus rather than the
     * interface. The column heading is what a reader can act on.
     *
     * টেবিলের সারির ভিতরের নিয়ন্ত্রণকে তার কলামের নামে ডাকা হয়, সারির
     * লেখায় নয় — নইলে তালিকাটা ইন্টারফেস নয়, ডেটার বর্ণনা হয়ে যেত।
     */
    const columnName = (element) => {
      const cell = element.closest("td");
      const row = element.closest("tr");
      if (!cell || !row) return "";
      const index = Array.prototype.indexOf.call(row.children, cell);
      const table = element.closest("table");
      const heading = table?.querySelectorAll("thead th")?.[index];
      const column = (heading?.innerText || "").replace(/\s+/g, " ").trim();
      const kind = element.tagName === "A" ? "link" : "button";
      return column ? `${column} — row ${kind}` : `row ${kind}`;
    };

    const nodes = Array.from(document.querySelectorAll(SELECTOR)).filter((element) => {
      const box = visibleBox(element);
      if (box.width < 4 || box.height < 4) return false;
      const style = getComputedStyle(element);
      if (style.visibility === "hidden" || style.display === "none") return false;
      if (element.hasAttribute("disabled") && element.tagName === "INPUT") return true;
      return true;
    });

    // Drop an element that contains another matched element: the outer
    // one is the control, the inner one is its decoration.
    const outermost = nodes.filter(
      (element) => !nodes.some((other) => other !== element && other.contains(element))
    );

    return outermost
      .map((element) => {
        const box = visibleBox(element);
        // A row control is identified by its column, and carries the
        // accessible name of the row it was read from as an example.
        // The names differ per row ("Delete Q014", "Delete Q015"), so
        // naming the control by its label would list the data; naming
        // it by its column lists the interface, and the example keeps
        // what a screen reader actually announces.
        //
        // সারির নিয়ন্ত্রণকে তার কলাম দিয়ে চেনা হয়, আর ওই সারিতে screen
        // reader যা পড়ত সেটা উদাহরণ হিসেবে রাখা হয়।
        const inRow = region(element) === "table row";
        const own = name(element);
        return {
          name: inRow ? columnName(element) || own : own,
          label: inRow ? own : undefined,
          tag: element.tagName.toLowerCase(),
          role: element.getAttribute("role") ?? "",
          region: region(element),
          disabled:
            element.hasAttribute("disabled") ||
            element.getAttribute("aria-disabled") === "true" ||
            element.classList.contains("ant-btn-disabled"),
          box: { x: box.x, y: box.y, width: box.width, height: box.height },
        };
      })
      .filter((control) => control.name !== "");
  });
}

/**
 * Draw a numbered badge over every control, so a table row can point at
 * a specific button rather than at "the one on the right".
 *
 * The overlay is injected for the shutter and removed afterwards: it
 * must never be mistaken for part of the product.
 */
async function markAndShoot(page, controls, file) {
  await page.evaluate((items) => {
    const layer = document.createElement("div");
    layer.id = "__role_markers__";
    Object.assign(layer.style, {
      position: "fixed",
      inset: "0",
      zIndex: "99999",
      pointerEvents: "none",
      font: "600 12px/1 ui-sans-serif, system-ui, sans-serif",
    });
    items.forEach((control, index) => {
      const outline = document.createElement("div");
      Object.assign(outline.style, {
        position: "absolute",
        left: `${control.box.x - 2}px`,
        top: `${control.box.y - 2}px`,
        width: `${control.box.width + 4}px`,
        height: `${control.box.height + 4}px`,
        border: "2px solid #B91C1C",
        borderRadius: "4px",
      });
      const badge = document.createElement("div");
      badge.textContent = String(index + 1);
      Object.assign(badge.style, {
        position: "absolute",
        left: `${Math.max(control.box.x - 10, 2)}px`,
        top: `${Math.max(control.box.y - 10, 2)}px`,
        minWidth: "18px",
        height: "18px",
        padding: "0 4px",
        borderRadius: "9px",
        background: "#B91C1C",
        color: "#ffffff",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        boxShadow: "0 0 0 2px #ffffff",
      });
      layer.append(outline, badge);
    });
    document.body.append(layer);
  }, controls);

  await page.screenshot({ path: file, fullPage: false });
  await page.evaluate(() => document.getElementById("__role_markers__")?.remove());
}

/**
 * Collapse repeated controls to one entry carrying how many there were.
 *
 * A corpus table has one "Copy id" button per row; marking 104 controls
 * produces an image nobody can read, and a table listing the same button
 * twenty times says nothing the count does not. The first occurrence
 * keeps its position, so the badge still points at a real control.
 *
 * একই নামের নিয়ন্ত্রণ বারবার থাকলে (টেবিলের প্রতি সারিতে একটা) সেগুলো
 * একটাই সারিতে মিলিয়ে দেওয়া হয়, সাথে কয়টা ছিল তার সংখ্যা।
 */
function collapse(controls) {
  /** @type {Map<string, object>} */
  const seen = new Map();
  for (const control of controls) {
    const key = `${control.region}:${control.name}`;
    const found = seen.get(key);
    if (found) {
      found.count += 1;
      // A row-level control is enabled if any of its copies is.
      found.disabled = found.disabled && control.disabled;
    } else {
      seen.set(key, { ...control, count: 1 });
    }
  }
  return [...seen.values()];
}

/**
 * The comparable shape of a screen's own controls.
 *
 * The sidebar is left out on purpose: it lists a different number of
 * entries for every role, so including it would make every screen
 * "different" and the gallery would hold four near-identical pictures of
 * each one. The menu difference is shown once, on the Overview screen,
 * which every role can open.
 *
 * তুলনায় sidebar ধরা হয় না — ওটা প্রতি role-এ আলাদা, তাই ধরলে প্রতিটা
 * স্ক্রিনেরই চারটে প্রায়-একরকম ছবি জমত। মেনুর পার্থক্য Overview স্ক্রিনে
 * একবারই দেখানো হয়।
 */
const signature = (controls) =>
  controls
    .filter((control) => control.region !== "sidebar")
    .map((control) => `${control.region}:${control.name}`)
    .join("|");

async function main() {
  const health = await checkPreconditions();
  console.log(
    `\n  ${BASE_URL} - ${health.documents_indexed} documents, ${health.chunks_indexed} chunks\n`
  );
  await mkdir(OUTPUT_DIR, { recursive: true });

  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    deviceScaleFactor: 1,
  });
  const page = await context.newPage();
  /** @type {Record<string, Record<string, object>>} */
  const report = {};
  /** Screen name → the control-set shapes already photographed. */
  const captured = new Map();

  try {
    for (const { role, email } of ROLES) {
      await signIn(page, email);
      report[role] = {};

      for (const screen of SCREENS) {
        if (RANK[role] < RANK[screen.minimumRole]) {
          // Photograph the refusal once, for the highest role that is
          // still refused: "Not available for your role" is the
          // behaviour this section exists to show, and a reader cannot
          // see it in a picture of the screen they are allowed to open.
          //
          // যে role-কে ফিরিয়ে দেওয়া হয় তার পর্দাটাও তোলা হয় — কারণ
          // "Not available for your role" নিজেই role-ভিত্তিক আচরণ।
          const refusedFile = resolve(OUTPUT_DIR, `${screen.name}-${role}-refused.png`);
          const highestRefused = RANK[screen.minimumRole] - 1 === RANK[role];
          await page.goto(`${BASE_URL}${screen.path}`, { waitUntil: "networkidle" });
          const controls = collapse(await inventory(page));
          if (highestRefused) {
            await markAndShoot(page, controls, refusedFile);
            console.log(`  ✓ ${screen.name}-${role}-refused.png  (${controls.length} controls)`);
          }
          report[role][screen.name] = { reachable: false, controls };
          continue;
        }
        await page.goto(`${BASE_URL}${screen.path}`, { waitUntil: "networkidle" });
        await page
          .getByText(new RegExp(screen.waitFor, "i"))
          .first()
          .waitFor({ timeout: 30_000 })
          .catch(() => {});
        if (screen.setUp) await screen.setUp(page).catch(() => {});
        await page.waitForTimeout(400);

        const controls = collapse(await inventory(page));
        report[role][screen.name] = { reachable: true, controls };

        // The admin is photographed on every screen. A lower role is
        // photographed only when its control set differs from every
        // variant of this screen already captured - comparing against
        // the admin alone would still produce two identical pictures
        // when, say, the analyst and the viewer see the same thing.
        //
        // নিচের role-এর ছবি তখনই তোলা হয় যখন তার নিয়ন্ত্রণ-তালিকা এই
        // স্ক্রিনের আগে তোলা প্রতিটা variant থেকেই আলাদা।
        const shape = signature(controls);
        const already = captured.get(screen.name) ?? new Set();
        if (role === "admin" || screen.everyRole || !already.has(shape)) {
          already.add(shape);
          captured.set(screen.name, already);
          const file = resolve(OUTPUT_DIR, `${screen.name}-${role}.png`);
          await markAndShoot(page, controls, file);
          console.log(`  ✓ ${screen.name}-${role}.png  (${controls.length} controls)`);
        } else {
          console.log(`  = ${screen.name}-${role}: same controls as a picture already taken`);
        }
      }

      await context.clearCookies();
      await page.evaluate(() => window.localStorage.clear());
    }
  } finally {
    await browser.close();
  }

  await writeFile(
    resolve(OUTPUT_DIR, "control-inventory.json"),
    `${JSON.stringify(report, null, 2)}\n`,
    "utf8"
  );
  console.log(`\n  Written to docs/screenshots/roles/\n`);
}

main().catch((error) => {
  console.error(`\n✗ ${error.message}\n`);
  process.exit(1);
});
