/**
 * Metric presentation. Formatting only — never computation.
 *
 * Every metric is computed once, in the Python harness, and sent as a
 * number. The browser formats and colours it. That separation is
 * deliberate: a metric computed in two places eventually disagrees with
 * itself, and then the number in the UI and the number in the README are
 * both defensible and different.
 *
 * সব metric Python-এ একবারই হিসাব হয়; ব্রাউজার শুধু দেখায়। দুই জায়গায়
 * হিসাব করলে একদিন দুটো আলাদা উত্তর দেবে, আর কোনটা ঠিক বোঝা যাবে না।
 */
import { env } from "@/shared/config/environment";

/**
 * Format a 0–1 metric.
 *
 * @param {number | null | undefined} value
 * @param {number} [precision]
 * @returns {string}
 */
export function formatMetric(value, precision = env.metric.precision) {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }
  return value.toFixed(precision);
}

/**
 * Format a 0–1 metric as a percentage.
 *
 * @param {number | null | undefined} value
 * @param {number} [precision]
 * @returns {string}
 */
export function formatPercent(value, precision = 1) {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "—";
  }
  return `${(value * 100).toFixed(precision)}%`;
}

/**
 * Which quality band a metric falls into.
 *
 * Thresholds come from `.env`, so the bands can be tightened without a
 * code change. They are presentation aids, not claims about the state of
 * the art — they exist so "0.62" is legible at a glance.
 *
 * @param {number | null | undefined} value
 * @returns {"unknown" | "poor" | "fair" | "good" | "excellent"}
 */
export function metricBand(value) {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return "unknown";
  }
  if (value >= env.metric.excellentMin) return "excellent";
  if (value >= env.metric.goodMin) return "good";
  if (value >= env.metric.fairMin) return "fair";
  return "poor";
}

/**
 * The colour for a metric value.
 *
 * @param {number | null | undefined} value
 * @param {{ inverted?: boolean }} [options] True when LOWER is better
 * @returns {string}
 */
export function metricColour(value, { inverted = false } = {}) {
  if (value === null || value === undefined || !Number.isFinite(value)) {
    return env.found.abstain;
  }
  // Over-abstention and hallucinated-figure rates are better near zero,
  // so the scale is flipped rather than duplicated.
  const effective = inverted ? 1 - value : value;
  const band = metricBand(effective);
  return (
    {
      excellent: env.metric.excellent,
      good: env.metric.good,
      fair: env.metric.fair,
      poor: env.metric.poor,
    }[band] ?? env.found.abstain
  );
}

/**
 * Render a confidence interval.
 *
 * @param {{ mean: number, lower: number, upper: number } | null | undefined} interval
 * @returns {string}
 */
export function formatInterval(interval) {
  if (!interval) return "—";
  const { lower, upper } = interval;
  return `[${formatMetric(lower)}, ${formatMetric(upper)}]`;
}

/**
 * Render a delta with an explicit sign.
 *
 * The sign matters: "+0.081" and "0.081" read identically at a glance but
 * only one of them states a direction.
 *
 * @param {number | null | undefined} delta
 * @param {number} [precision]
 * @returns {string}
 */
export function formatDelta(delta, precision = env.metric.precision) {
  if (delta === null || delta === undefined || !Number.isFinite(delta)) {
    return "—";
  }
  const sign = delta > 0 ? "+" : "";
  return `${sign}${delta.toFixed(precision)}`;
}

/**
 * Colour for a delta. Green up, red down, neutral at zero.
 *
 * @param {number | null | undefined} delta
 * @returns {string}
 */
export function deltaColour(delta) {
  if (!Number.isFinite(delta) || delta === 0) return env.found.abstain;
  return delta > 0 ? env.status.success : env.status.error;
}

/**
 * Format a p-value, with a floor rather than a false "0".
 *
 * A permutation test with N resamples cannot report a p-value below
 * 1/(N+1). Printing "0.0000" would claim more certainty than the method
 * can support, so the floor is shown as a bound instead.
 *
 * @param {number | null | undefined} p
 * @param {number} [permutations]
 * @returns {string}
 */
export function formatPValue(p, permutations = 5000) {
  if (p === null || p === undefined || !Number.isFinite(p)) return "—";
  const floor = 1 / (permutations + 1);
  if (p <= floor) return `< ${floor.toFixed(4)}`;
  return p.toFixed(4);
}

/**
 * Plain-language reading of an effect size (Cohen's d).
 *
 * Reported next to significance because "significant but negligible" is
 * a real and common outcome that a p-value alone conceals.
 *
 * @param {number | null | undefined} d
 * @returns {string}
 */
export function describeEffectSize(d) {
  if (d === null || d === undefined || !Number.isFinite(d)) return "—";
  const magnitude = Math.abs(d);
  if (magnitude < 0.2) return "negligible";
  if (magnitude < 0.5) return "small";
  if (magnitude < 0.8) return "medium";
  return "large";
}

/**
 * Latency, in the unit a reader can hold in their head.
 *
 * @param {number | null | undefined} milliseconds
 * @returns {string}
 */
export function formatLatency(milliseconds) {
  if (!Number.isFinite(milliseconds)) return "—";
  if (milliseconds < 1000) return `${Math.round(milliseconds)} ms`;
  if (milliseconds < 60_000) return `${(milliseconds / 1000).toFixed(1)} s`;
  return `${Math.floor(milliseconds / 60_000)}m ${Math.round((milliseconds % 60_000) / 1000)}s`;
}

/**
 * Format an estimated cost in USD.
 *
 * Zero is rendered as "free", not "$0.0000" — the distinction between a
 * local run and a paid run is the point, and "free" says it.
 *
 * @param {number | null | undefined} usd
 * @returns {string}
 */
export function formatCost(usd) {
  if (!Number.isFinite(usd)) return "—";
  if (usd === 0) return "free";
  if (usd < 0.01) return `$${usd.toFixed(5)}`;
  return `$${usd.toFixed(2)}`;
}

/** Human labels for the retrieval-provenance values. */
export const FOUND_BY_LABELS = Object.freeze({
  both: "Both retrievers",
  dense: "Dense only",
  sparse: "Lexical only",
  unknown: "Unknown",
});

/**
 * Colour for a passage's provenance.
 *
 * @param {string} foundBy
 * @returns {string}
 */
export function foundByColour(foundBy) {
  return (
    {
      both: env.found.both,
      dense: env.found.dense,
      sparse: env.found.sparse,
    }[foundBy] ?? env.found.abstain
  );
}
