/**
 * Print the origin the served Content-Security-Policy must allow.
 *
 * The bundle talks to `VITE_API_BASE_URL`, and the CSP of the nginx that
 * serves the bundle has to name the same origin or the browser blocks
 * every call the application makes. Keeping the two in step by hand is
 * what failed: the CSP carried a literal `http://localhost:8000` and an
 * image built for any other API address served a UI that could not even
 * sign in, with a console message as its only diagnosis.
 *
 * The default is read out of `environment.js` instead of being retyped,
 * so the fallback the bundle uses and the fallback the CSP uses cannot
 * disagree.
 *
 * bundle কথা বলে `VITE_API_BASE_URL`-এর সঙ্গে, আর যে nginx সেই bundle
 * পরিবেশন করে তার CSP-তেও ঠিক সেই origin থাকতে হয় — নইলে ব্রাউজার
 * প্রতিটা কল আটকে দেয়। হাতে মিলিয়ে রাখার চেষ্টাই ব্যর্থ হয়েছিল, তাই
 * default-ও `environment.js` থেকেই পড়া হচ্ছে, আবার লেখা হচ্ছে না।
 */
import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const source = readFileSync(
  resolve(here, "../src/shared/config/environment.js"),
  "utf8"
);

const match = source.match(/read\(\s*"VITE_API_BASE_URL",\s*"([^"]*)"/);
if (!match) {
  throw new Error(
    "environment.js no longer declares a default for VITE_API_BASE_URL; " +
      "the CSP origin cannot be derived from it."
  );
}

const configured = process.env.VITE_API_BASE_URL || match[1];
process.stdout.write(new URL(configured).origin);
