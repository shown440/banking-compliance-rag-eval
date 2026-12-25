/**
 * The claim this project makes, exercised against the real stack:
 * every answer cites its sources, or the system declines.
 *
 * These four specs are the ones worth running slowly. Each covers a path
 * that only exists when the frontend, the API, the index and the model
 * are all present at once.
 *
 * এই চারটা পথ তখনই থাকে যখন frontend, API, index আর model একসঙ্গে চালু —
 * তাই এগুলো ধীরে চললেও চালানো দরকার।
 */
import { expect, test } from "@playwright/test";

import { ACCOUNTS, API_BASE_URL, ask, signIn } from "./helpers";

test.describe("Asking a question", () => {
  test.beforeEach(async ({ page }) => {
    await signIn(page, ACCOUNTS.viewer);
  });

  test("an answer arrives with the passages it was given", async ({ page }) => {
    const outcome = await ask(
      page,
      "What is the cash transaction reporting threshold?"
    );

    // The evidence panel is shown either way. An answer without its
    // evidence is not auditable, and auditability is the whole claim.
    await expect(page.getByText(/Context given to the model/)).toBeVisible();

    if (outcome === "answer") {
      // A citation count of zero would mean the citation requirement is
      // not being enforced — the system should have abstained instead.
      await expect(page.getByText(/^Citations \(/)).toBeVisible();
      await expect(page.getByText(/Citations \(0\)/)).toHaveCount(0);
    }
  });

  test("progress is reported while the model works", async ({ page }) => {
    /**
     * The streaming path, asserted on the event stream rather than on the
     * progress card. With a stub generator the whole answer can arrive in
     * under a frame, so a DOM assertion here is a race the test loses
     * about half the time — and a flaky accessibility-adjacent spec is
     * worse than none. The stream itself is the contract: stages in
     * order, passages before the answer, exactly one terminator.
     *
     * draft text নয়, stage report-ই এখানে দেখা হয় — আর সেটা DOM-এ নয়,
     * event stream-এ, কারণ stub generator এক frame-এর আগেই শেষ করে ফেলে।
     */
    await page.goto("/ask");
    await page
      .getByLabel("Question")
      .fill("Within how many days must a cash transaction be reported?");

    const [response] = await Promise.all([
      page.waitForResponse((candidate) =>
        candidate.url().includes("/ask/stream")
      ),
      page.locator('button[type="submit"]').click(),
    ]);
    expect(response.status()).toBe(200);

    const body = await response.text();
    expect(body).toContain("event: stage");
    expect(body).toContain("event: passages");
    expect(body).toContain("event: answer");
    expect(body.match(/event: done/g)).toHaveLength(1);
    // Passages reach the reader before the answer does, which is the
    // reason the streaming path exists at all.
    expect(body.indexOf("event: passages")).toBeLessThan(
      body.indexOf("event: answer")
    );

    // And the screen settles on a rendered answer, not on the spinner.
    await expect(
      page
        .getByText("Answer", { exact: true })
        .or(page.getByText("Declined to answer"))
    ).toBeVisible({ timeout: 150_000 });
  });

  test("a question the corpus cannot answer is declined, with a reason", async ({
    page,
  }) => {
    /**
     * The strongest abstention test in the golden set: the corpus
     * REFERENCES Circular 19 of 2016 but does not contain it, so
     * retrieval returns apparently-relevant context and the system must
     * decline anyway. A tool that answers this is worse than no tool.
     */
    const health = await page.request.get(`${API_BASE_URL}/api/v1/health`);
    const generator = String((await health.json()).generator ?? "");
    // The stub generator assembles its answer from the passages and
    // cannot judge whether they answer the question, so it never emits
    // the abstention sentinel. Skipped rather than weakened: an
    // abstention spec that accepts an answer asserts nothing.
    //
    // echo generator বুঝতে পারে না passage-এ উত্তর আছে কি না, তাই এখানে
    // skip — দুর্বল করে পাশ করানো হয়নি।
    test.skip(
      generator.startsWith("echo"),
      `Generator "${generator}" cannot abstain; run with a real model.`
    );

    const outcome = await ask(
      page,
      "What penalties were set out in Circular 19 of 2016?"
    );

    expect(outcome).toBe("abstention");
    await expect(page.getByText(/Abstention reason:/)).toBeVisible();
    await expect(
      page.getByText(/Declining is a correct outcome here/)
    ).toBeVisible();
  });

  test("the synthetic-corpus warning is never hidden", async ({ page }) => {
    /**
     * Presenting fabricated text as real regulatory guidance is the one
     * thing this project must not do, so the banner is part of the
     * contract rather than decoration.
     */
    await page.goto("/ask");
    await expect(page.getByText(/SYNTHETIC/i).first()).toBeVisible();
  });
});

test.describe("Authorisation", () => {
  test("a viewer is not offered the review queue", async ({ page }) => {
    /**
     * UX, not security — the API enforces it too, and the integration
     * suite asserts the 403. What this covers is that a viewer is not
     * shown a screen that can only ever refuse them.
     */
    await signIn(page, ACCOUNTS.viewer);
    await expect(
      page.getByRole("menuitem", { name: /Answer Feedback/i })
    ).toHaveCount(0);
  });

  test("a viewer who types the path is told why, not shown a blank panel", async ({
    page,
  }) => {
    /**
     * Hiding the menu entry does not stop anyone typing the URL. The API
     * refuses the request either way, so this is about what the person
     * sees when it does: before the router read the same role table the
     * sidebar reads, the screen rendered, its first query came back 403,
     * and the panel stayed empty with the reason only in the console.
     *
     * মেনু লুকালেই কেউ URL লিখতে পারবে না — তা নয়। API দুই ক্ষেত্রেই
     * মানা করে; এখানে দেখা হচ্ছে মানুষটা তখন কী দেখে।
     */
    await signIn(page, ACCOUNTS.viewer);
    await page.goto("/feedback");
    await expect(page.getByText(/Not available for your role/i)).toBeVisible();
    await expect(page.getByText(/needs the "reviewer" role/i)).toBeVisible();
  });

  test("a reviewer reaches the review queue", async ({ page }) => {
    await signIn(page, ACCOUNTS.reviewer);
    await page.getByRole("menuitem", { name: /Answer Feedback/i }).click();
    await expect(
      page.getByRole("heading", { name: /Answer feedback/i })
    ).toBeVisible();
  });

  test("signing out ends the session", async ({ page }) => {
    await signIn(page, ACCOUNTS.viewer);
    // By accessible name, not by icon: the trigger is a <button
    // aria-label="Account menu">, and an icon's img role is an antd
    // implementation detail that a version bump can change.
    await page.getByRole("button", { name: /account menu/i }).click();
    await page.getByText(/Sign out/i).click();
    await expect(page).toHaveURL(/\/login/);
  });
});
