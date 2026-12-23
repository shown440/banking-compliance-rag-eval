/**
 * Metric presentation tests.
 *
 * The formatting rules here carry meaning, so they are asserted rather
 * than assumed: a p-value floor that prints as "0.0000" claims more
 * certainty than a permutation test can support, and an unsigned delta
 * states no direction.
 *
 * এই ফরম্যাটিং-এর নিয়মগুলোর অর্থ আছে — p-value একদম "0" দেখানো মানে
 * এমন নিশ্চয়তার দাবি, যেটা permutation test দিতে পারে না।
 */
import { describe, expect, it } from "vitest";

import {
  describeEffectSize,
  formatCost,
  formatDelta,
  formatLatency,
  formatMetric,
  formatPValue,
  metricBand,
} from "@/utils/metrics";

describe("formatMetric", () => {
  it("renders to three decimals by default", () => {
    expect(formatMetric(0.9842)).toBe("0.984");
  });

  it("renders an em dash for a missing value, not 0.000", () => {
    // 0.000 is a real score. "Not measured" must look different from it.
    expect(formatMetric(null)).toBe("—");
    expect(formatMetric(undefined)).toBe("—");
    expect(formatMetric(Number.NaN)).toBe("—");
  });

  it("renders a genuine zero as a number", () => {
    expect(formatMetric(0)).toBe("0.000");
  });
});

describe("metricBand", () => {
  it("bands against the configured thresholds", () => {
    expect(metricBand(0.95)).toBe("excellent");
    expect(metricBand(0.75)).toBe("good");
    expect(metricBand(0.6)).toBe("fair");
    expect(metricBand(0.2)).toBe("poor");
  });

  it("reports unknown for a missing value", () => {
    expect(metricBand(null)).toBe("unknown");
  });
});

describe("formatDelta", () => {
  it("always shows a sign for a positive delta", () => {
    expect(formatDelta(0.0812)).toBe("+0.081");
  });

  it("keeps the minus sign", () => {
    expect(formatDelta(-0.0812)).toBe("-0.081");
  });

  it("renders zero without a sign", () => {
    expect(formatDelta(0)).toBe("0.000");
  });
});

describe("formatPValue", () => {
  it("reports a bound rather than zero at the permutation floor", () => {
    // 5000 permutations cannot resolve below 1/5001. Printing "0.0000"
    // would overstate what the method can support.
    expect(formatPValue(0.0001, 5000)).toBe("< 0.0002");
    expect(formatPValue(0, 5000)).toBe("< 0.0002");
  });

  it("prints an ordinary p-value to four decimals", () => {
    expect(formatPValue(0.0432, 5000)).toBe("0.0432");
  });

  it("handles a missing value", () => {
    expect(formatPValue(null)).toBe("—");
  });
});

describe("describeEffectSize", () => {
  it("uses the conventional Cohen's d bands", () => {
    expect(describeEffectSize(0.1)).toBe("negligible");
    expect(describeEffectSize(0.3)).toBe("small");
    expect(describeEffectSize(0.6)).toBe("medium");
    expect(describeEffectSize(1.2)).toBe("large");
  });

  it("is sign-independent", () => {
    expect(describeEffectSize(-0.6)).toBe("medium");
  });
});

describe("formatLatency", () => {
  it("uses milliseconds below a second", () => {
    expect(formatLatency(742)).toBe("742 ms");
  });

  it("switches to seconds", () => {
    expect(formatLatency(6710)).toBe("6.7 s");
  });

  it("switches to minutes and seconds", () => {
    expect(formatLatency(125000)).toBe("2m 5s");
  });
});

describe("formatCost", () => {
  it("says free rather than $0.0000", () => {
    // The distinction between a local run and a paid one is the point.
    expect(formatCost(0)).toBe("free");
  });

  it("uses five decimals for a very small spend", () => {
    expect(formatCost(0.00234)).toBe("$0.00234");
  });

  it("uses two decimals for an ordinary spend", () => {
    expect(formatCost(1.2345)).toBe("$1.23");
  });
});
