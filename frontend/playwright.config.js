/**
 * End-to-end configuration.
 *
 * These specs run against a REAL stack — the built frontend, the API, and
 * Postgres with the corpus ingested — because what they exist to catch is
 * precisely what a component test cannot: an auth flow that works in
 * isolation and fails behind the proxy, a route that renders only when
 * the index is populated, a cited answer whose citation does not resolve.
 *
 * `make up` brings that stack up; these specs do not start it. Starting
 * Docker from a test runner hides whether the stack is healthy inside a
 * test timeout, and the first failure then points at the wrong thing.
 *
 * এই টেস্টগুলো সত্যিকারের stack-এর বিপরীতে চলে — component টেস্ট যা ধরতে
 * পারে না (auth, proxy, index ভরা আছে কি না) সেগুলোই এখানে ধরা পড়ে।
 */
import { defineConfig, devices } from "@playwright/test";

const BASE_URL = process.env.E2E_BASE_URL ?? "http://localhost:5173";

export default defineConfig({
  testDir: "./e2e",
  // A local model answers in seconds, not milliseconds, and the point of
  // these specs is the real path — so the budget is generous rather than
  // the answer being mocked away.
  timeout: 180_000,
  expect: { timeout: 30_000 },
  // Serial: the specs sign in as the same seeded accounts and one of them
  // writes feedback. Parallel runs would interleave those writes and the
  // failure would look like a flaky assertion rather than a shared
  // fixture.
  workers: 1,
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["github"], ["list"]] : [["list"]],
  use: {
    baseURL: BASE_URL,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    video: "off",
  },
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] },
    },
  ],
});
