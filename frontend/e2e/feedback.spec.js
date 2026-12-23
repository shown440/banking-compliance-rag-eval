/**
 * The feedback loop, end to end: a reader's verdict becomes a reviewer's
 * queue item.
 *
 * Promotion into the golden set is deliberately NOT exercised here. It
 * writes a real golden question, and a test that adds labels to the
 * dataset every metric rests on — then deletes them — is one failed
 * cleanup away from changing a published number. The API-level
 * integration suite covers promotion against a transaction it controls.
 *
 * promote করা হয়নি ইচ্ছে করেই: সেটা সত্যিকারের golden question লেখে, আর
 * cleanup একবার ব্যর্থ হলেই প্রকাশিত সংখ্যা বদলে যেত।
 */
import { expect, test } from "@playwright/test";

import { ACCOUNTS, ask, signIn } from "./helpers";

test("a verdict on an answer reaches the review queue", async ({ page }) => {
  const question = `E2E probe: what is the cash transaction reporting threshold? (${Date.now()})`;

  await signIn(page, ACCOUNTS.viewer);
  await ask(page, question);

  // By accessible name: "the last textbox on the page" silently matched
  // whatever rendered last, which is how this spec came to hang.
  await page
    .getByRole("textbox", { name: /what was wrong with this answer/i })
    .fill("E2E probe comment.");
  await page.getByRole("button", { name: /Incomplete/i }).click();
  await expect(page.getByText(/Recorded for review/i)).toBeVisible();
  // The reader is told the label is not added automatically. Promising
  // an immediate fix that is not coming would be the dishonest option.
  await expect(page.getByText(/not added automatically/i)).toBeVisible();

  await signIn(page, ACCOUNTS.reviewer);
  await page.goto("/feedback");

  // Scoped to THIS run's row, by the timestamp in the question. An
  // earlier draft matched the comment text alone, which every previous
  // run had also written — so the assertion failed on the accumulated
  // rows rather than on anything about this one.
  //
  // এই run-এর সারিতেই দেখা হচ্ছে (প্রশ্নে timestamp আছে) — আগের draft শুধু
  // comment মেলাত, যা প্রতিটা run-ই লিখেছে।
  const row = page.locator("tr", { hasText: question });
  await expect(row).toHaveCount(1);
  await expect(row.getByText("E2E probe comment.")).toBeVisible();

  // Dismissed rather than left in the queue, so a repeated run does not
  // accumulate rows a human has to clear.
  await row.getByText(/Dismiss/).click();
  await expect(page.getByText(/Dismissed\./)).toBeVisible();
  await expect(page.locator("tr", { hasText: question })).toHaveCount(0);
});
