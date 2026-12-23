/**
 * An accessibility audit that runs, rather than a claim that antd is
 * accessible.
 *
 * The project used semantic antd components, `aria-label`s and visible
 * focus rings throughout — and that is exactly the kind of claim this
 * repository is not allowed to make without a command behind it. axe is
 * that command.
 *
 * What it checks is a floor, not a ceiling: axe catches contrast, missing
 * names, bad roles and broken landmark structure. It cannot tell whether a
 * screen makes sense to someone navigating by keyboard, so the keyboard
 * path through the Ask form is asserted separately below.
 *
 * axe যা ধরে সেটা সর্বনিম্ন শর্ত — contrast, নাম, role, landmark। কিন্তু
 * keyboard দিয়ে স্ক্রিনটা আদৌ ব্যবহারযোগ্য কি না সেটা সে বলতে পারে না, তাই
 * সেটা আলাদা করে পরীক্ষা করা হয়েছে।
 */
import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

import { ACCOUNTS, signIn } from "./helpers";

/** WCAG 2.1 A and AA. The level a public-facing tool should meet. */
const TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"];

/**
 * @param {import("@playwright/test").Page} page
 * @returns {Promise<Array<Object>>}
 */
async function violations(page) {
  const results = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  return results.violations;
}

/** A readable failure: axe's raw output is unusable in a diff. */
function describe(found) {
  return found
    .map((v) => `${v.id} (${v.impact}): ${v.nodes.length}× — ${v.help}`)
    .join("\n");
}

test.describe("Accessibility", () => {
  test("the login page has no WCAG A/AA violations", async ({ page }) => {
    /** The only page an unauthenticated visitor can reach. */
    await page.goto("/login");
    const found = await violations(page);
    expect(describe(found)).toBe("");
  });

  for (const path of ["/", "/ask", "/corpus", "/evaluation"]) {
    test(`${path} has no WCAG A/AA violations`, async ({ page }) => {
      await signIn(page, ACCOUNTS.admin);
      await page.goto(path);
      // Wait for the data, not a timer: auditing a skeleton audits nothing.
      await page.waitForLoadState("networkidle");
      const found = await violations(page);
      expect(describe(found)).toBe("");
    });
  }

  test("the Ask form can be completed without a mouse", async ({ page }) => {
    /**
     * The one interaction a compliance analyst repeats all day. Enter
     * submits and Shift+Enter inserts a newline, which is a deliberate
     * choice in the component and would be easy to regress.
     */
    await signIn(page, ACCOUNTS.viewer);
    await page.goto("/ask");

    await page.getByLabel("Question").focus();
    await page.keyboard.type(
      "What is the cash transaction reporting threshold?"
    );
    await page.keyboard.press("Enter");

    await expect(
      page.getByText(
        /Searching the corpus|Context given to the model|Declined to answer/
      )
    ).toBeVisible({ timeout: 150_000 });
  });
});
