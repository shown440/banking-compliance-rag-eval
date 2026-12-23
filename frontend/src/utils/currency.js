/**
 * Money formatting. **No floating-point arithmetic, ever.**
 *
 * The rule in this codebase: the backend sends integer minor units
 * (poisha), this module formats them, and nothing in the browser divides
 * or multiplies a monetary value. `0.1 + 0.2 !== 0.3` in JavaScript, and
 * a regulatory threshold rendered as `999999.9999999999` destroys the
 * credibility of the answer it appears in.
 *
 * এই কোডে টাকার হিসাব float-এ করা হয় না। backend পাঠায় integer poisha,
 * এই module শুধু ফরম্যাট করে — ব্রাউজারে কোনো ভাগ বা গুণ হয় না।
 */
import { env } from "@/shared/config/environment";

/** Minor units per major unit (poisha per taka, cents per dollar). */
export const MINOR_UNITS_PER_MAJOR = 100;

/**
 * Format integer minor units as a currency string.
 *
 * Division by 100 is safe here and only here: the result goes straight
 * into `toFixed(2)` for display and is never fed back into arithmetic.
 *
 * @param {number} minorUnits Integer minor units, e.g. 100000000 for ৳10,00,000
 * @param {{ symbol?: string, lakhCrore?: boolean, showSymbol?: boolean }} [options]
 * @returns {string}
 * @example
 * formatMinorUnits(100000000) // "৳10,00,000.00"
 */
export function formatMinorUnits(minorUnits, options = {}) {
  const {
    symbol = env.locale.currencySymbol,
    lakhCrore = env.locale.useLakhCroreGrouping,
    showSymbol = true,
  } = options;

  if (!Number.isFinite(minorUnits))
    return showSymbol ? `${symbol}0.00` : "0.00";

  const isNegative = minorUnits < 0;
  const absolute = Math.abs(Math.round(minorUnits));
  const major = Math.floor(absolute / MINOR_UNITS_PER_MAJOR);
  const minor = absolute % MINOR_UNITS_PER_MAJOR;

  const grouped = lakhCrore ? groupLakhCrore(major) : groupThousands(major);
  const minorPart = String(minor).padStart(2, "0");
  const sign = isNegative ? "-" : "";
  const prefix = showSymbol ? symbol : "";

  return `${sign}${prefix}${grouped}.${minorPart}`;
}

/**
 * South-Asian 2-2-3 digit grouping: 1234567 → "12,34,567".
 *
 * This is how figures appear in Bangladeshi regulatory text, so a
 * threshold shown as "1,000,000" when the source says "10,00,000" reads
 * as a different number to the person checking it.
 *
 * @param {number} value Non-negative integer
 * @returns {string}
 */
export function groupLakhCrore(value) {
  const digits = String(Math.abs(Math.trunc(value)));
  if (digits.length <= 3) return digits;

  const lastThree = digits.slice(-3);
  let head = digits.slice(0, -3);
  const pairs = [];
  while (head.length > 2) {
    pairs.unshift(head.slice(-2));
    head = head.slice(0, -2);
  }
  if (head.length > 0) pairs.unshift(head);

  return `${pairs.join(",")},${lastThree}`;
}

/**
 * International 3-digit grouping: 1234567 → "1,234,567".
 *
 * @param {number} value
 * @returns {string}
 */
export function groupThousands(value) {
  return String(Math.abs(Math.trunc(value))).replace(
    /\B(?=(\d{3})+(?!\d))/g,
    ","
  );
}

/**
 * Parse a user-typed amount into integer minor units.
 *
 * Returns `null` rather than `NaN` or `0` for unparseable input: `0` is a
 * valid amount and would be indistinguishable from a parse failure, which
 * is exactly the kind of ambiguity that turns into a wrong figure.
 *
 * @param {string} text
 * @returns {number | null}
 */
export function parseToMinorUnits(text) {
  if (typeof text !== "string") return null;
  const cleaned = text.replace(/[,\s৳$]/g, "").trim();
  if (cleaned === "" || !/^-?\d+(\.\d{0,2})?$/.test(cleaned)) return null;

  const isNegative = cleaned.startsWith("-");
  const [major, minor = ""] = cleaned.replace("-", "").split(".");
  const minorPadded = minor.padEnd(2, "0").slice(0, 2);
  const total =
    Number(major) * MINOR_UNITS_PER_MAJOR + Number(minorPadded || "0");

  return isNegative ? -total : total;
}

/**
 * Format a figure that arrived as a plain string from a document.
 *
 * Used for the amounts the backend's guardrail extracted. The value is
 * NOT re-parsed into a number — it is shown exactly as the backend
 * normalised it, because the entire point of that guardrail is comparing
 * figures as written.
 *
 * @param {string} amount
 * @returns {string}
 */
export function formatExtractedAmount(amount) {
  const [whole, fraction = "00"] = String(amount).split(".");
  const numeric = Number(whole.replace(/\D/g, ""));
  if (!Number.isFinite(numeric)) return String(amount);
  const grouped = env.locale.useLakhCroreGrouping
    ? groupLakhCrore(numeric)
    : groupThousands(numeric);
  return `${env.locale.currencySymbol}${grouped}.${fraction.padEnd(2, "0").slice(0, 2)}`;
}
