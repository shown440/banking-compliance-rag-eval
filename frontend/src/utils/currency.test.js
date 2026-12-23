/**
 * Money formatting tests.
 *
 * These exist because this is the one place in the frontend where a
 * silent error is expensive: a regulatory threshold rendered with the
 * wrong grouping reads as a different number to the person checking it,
 * and "৳1,000,000" when the source says "৳10,00,000" undermines the
 * answer it appears in.
 *
 * টাকার ফরম্যাট ভুল হলে পাঠক আলাদা সংখ্যা পড়েন। "10,00,000" আর
 * "1,000,000" একই মান, কিন্তু যে নিয়মে লেখা আছে সেভাবেই দেখানো দরকার।
 */
import { describe, expect, it } from "vitest";

import {
  formatMinorUnits,
  groupLakhCrore,
  groupThousands,
  parseToMinorUnits,
} from "@/utils/currency";

describe("groupLakhCrore", () => {
  it("applies South-Asian 2-2-3 grouping", () => {
    expect(groupLakhCrore(1234567)).toBe("12,34,567");
  });

  it("leaves three digits or fewer alone", () => {
    expect(groupLakhCrore(999)).toBe("999");
    expect(groupLakhCrore(1)).toBe("1");
  });

  it("groups exactly at the lakh boundary", () => {
    expect(groupLakhCrore(100000)).toBe("1,00,000");
  });

  it("handles a crore", () => {
    expect(groupLakhCrore(10000000)).toBe("1,00,00,000");
  });

  it("formats the CTR threshold as the source document writes it", () => {
    // The synthetic AML guidelines state "BDT 10,00,000 or above".
    expect(groupLakhCrore(1000000)).toBe("10,00,000");
  });
});

describe("groupThousands", () => {
  it("applies international 3-digit grouping", () => {
    expect(groupThousands(1234567)).toBe("1,234,567");
  });

  it("differs from lakh grouping for the same value", () => {
    expect(groupThousands(1000000)).not.toBe(groupLakhCrore(1000000));
  });
});

describe("formatMinorUnits", () => {
  it("formats integer poisha as taka", () => {
    expect(formatMinorUnits(100000000)).toBe("৳10,00,000.00");
  });

  it("keeps the minor part", () => {
    expect(formatMinorUnits(12345)).toBe("৳123.45");
  });

  it("pads a single-digit minor part", () => {
    expect(formatMinorUnits(1205)).toBe("৳12.05");
  });

  it("handles negatives with the sign before the symbol", () => {
    expect(formatMinorUnits(-12345)).toBe("-৳123.45");
  });

  it("honours international grouping when asked", () => {
    expect(formatMinorUnits(100000000, { lakhCrore: false, symbol: "$" })).toBe(
      "$1,000,000.00"
    );
  });

  it("returns a zero rather than NaN for non-finite input", () => {
    expect(formatMinorUnits(Number.NaN)).toBe("৳0.00");
  });
});

describe("parseToMinorUnits", () => {
  it("parses a plain amount", () => {
    expect(parseToMinorUnits("1000")).toBe(100000);
  });

  it("parses an amount with grouping separators", () => {
    expect(parseToMinorUnits("10,00,000")).toBe(100000000);
  });

  it("parses two decimal places", () => {
    expect(parseToMinorUnits("123.45")).toBe(12345);
  });

  it("pads one decimal place", () => {
    expect(parseToMinorUnits("123.4")).toBe(12340);
  });

  it("returns null for unparseable input, not zero", () => {
    // 0 is a valid amount, so a parse failure must be distinguishable
    // from it — otherwise a typo silently becomes "nothing".
    expect(parseToMinorUnits("abc")).toBeNull();
    expect(parseToMinorUnits("")).toBeNull();
    expect(parseToMinorUnits("1.234")).toBeNull();
  });

  it("round-trips through formatMinorUnits", () => {
    const minor = parseToMinorUnits("10,00,000");
    expect(formatMinorUnits(minor)).toBe("৳10,00,000.00");
  });

  it("never introduces floating-point drift", () => {
    // The reason this module exists: 0.1 + 0.2 !== 0.3 in JavaScript.
    const a = parseToMinorUnits("0.10");
    const b = parseToMinorUnits("0.20");
    expect(a + b).toBe(parseToMinorUnits("0.30"));
  });
});
