/**
 * Shared steps for the end-to-end specs.
 *
 * The demo accounts come from `clauselens users seed`, which `make up`
 * runs. Their passwords are in `.env.example` and are deliberately not
 * secrets: the whole stack is local and the corpus is synthetic.
 */
import { expect } from "@playwright/test";

/**
 * Where the API is, for the few assertions that read it directly rather
 * than through the UI. Defaults to the port `make up` publishes.
 *
 * API-এর ঠিকানা — যে দু-একটা assertion সরাসরি API পড়ে, তাদের জন্য।
 */
export const API_BASE_URL =
  process.env.E2E_API_BASE_URL ?? "http://127.0.0.1:8000";

export const ACCOUNTS = {
  viewer: { email: "viewer@example.com", password: "ChangeMe#2026" },
  reviewer: { email: "reviewer@example.com", password: "ChangeMe#2026" },
  admin: { email: "admin@example.com", password: "ChangeMe#2026" },
};

/**
 * Sign in through the real login form.
 *
 * Not through the API with a token injected into storage: the token is
 * held in a module variable precisely so that it is NOT in storage, so a
 * shortcut would be testing a code path the application does not have.
 *
 * @param {import("@playwright/test").Page} page
 * @param {{ email: string, password: string }} account
 */
export async function signIn(page, account) {
  // Sign out first if this page is already inside the application.
  //
  // Visiting /login while authenticated renders the form for one frame
  // and then redirects to the dashboard, so "wait for the Email field"
  // succeeds and the very next `fill` fails with "element was detached
  // from the DOM". Checking for the application shell instead is not a
  // race: at the start of a spec the page is blank and the check is a
  // no-op, and mid-spec the shell is already rendered.
  //
  // login করা অবস্থায় /login-এ গেলে form এক frame দেখা যায়, তারপরই
  // dashboard-এ redirect — তাই field খোঁজা race; shell আছে কি না সেটাই
  // দেখা হয়।
  if ((await page.getByRole("button", { name: /account menu/i }).count()) > 0) {
    await signOut(page);
  }

  await page.goto("/login");
  await page.getByLabel("Email").waitFor({ state: "visible", timeout: 30_000 });

  await page.getByLabel("Email").fill(account.email);
  await page.getByLabel("Password").fill(account.password);

  // A whole suite signing in repeatedly from one address trips the
  // login rate limit (ten per minute in production). That arrives as a
  // 429 and then as a 30-second timeout on the URL below, which reads
  // like a broken login rather than a working limiter — so it is named.
  //
  // পুরো suite বারবার login করলে rate limit লাগে — তখন নিচের timeout-টা
  // ভুল কারণ দেখায়, তাই 429 আলাদা করে বলা হচ্ছে।
  const [response] = await Promise.all([
    page.waitForResponse(
      (candidate) => candidate.url().includes("/auth/login"),
      { timeout: 30_000 }
    ),
    page.getByRole("button", { name: /sign in/i }).click(),
  ]);
  if (response.status() === 429) {
    throw new Error(
      "Sign-in was rate limited (429). Raise RATE_LIMIT_LOGIN_PER_MINUTE " +
        "for the test stack, as .github/workflows/ci.yml does."
    );
  }

  await expect(page).toHaveURL(/\/$|\/#\/$/, { timeout: 30_000 });
}

/**
 * Sign out through the account menu, the way a person does.
 *
 * @param {import("@playwright/test").Page} page
 */
export async function signOut(page) {
  await page.getByRole("button", { name: /account menu/i }).click();
  await page.getByText(/Sign out/i).click();
  await expect(page).toHaveURL(/\/login/, { timeout: 30_000 });
}

/**
 * Ask a question on the Ask screen and wait for a settled outcome.
 *
 * Returns which outcome occurred, because both are correct: an abstention
 * is a result in this system, and a spec that treated it as a failure
 * would be asserting the opposite of the project's central claim.
 *
 * @param {import("@playwright/test").Page} page
 * @param {string} question
 * @returns {Promise<"answer" | "abstention">}
 */
export async function ask(page, question) {
  await page.goto("/ask");
  await page.getByLabel("Question").fill(question);
  await page.locator('button[type="submit"]').click();

  const answered = page.getByText("Answer", { exact: true });
  const declined = page.getByText("Declined to answer");
  await expect(answered.or(declined)).toBeVisible({ timeout: 150_000 });
  return (await declined.isVisible()) ? "abstention" : "answer";
}
