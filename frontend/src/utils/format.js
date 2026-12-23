/**
 * Dates, text and identifier formatting.
 *
 * All timestamps arrive from the API as UTC ISO-8601 strings and are
 * displayed in `VITE_DISPLAY_TIMEZONE`. Conversion happens only here, so
 * there is exactly one place where a timezone bug can live.
 *
 * সব timestamp UTC-তে আসে, দেখানো হয় local timezone-এ। রূপান্তর শুধু
 * এখানেই হয় — তাই timezone-এর ভুল একটাই জায়গায় থাকতে পারে।
 */
import dayjs from "dayjs";
import timezone from "dayjs/plugin/timezone";
import utc from "dayjs/plugin/utc";

import { env } from "@/shared/config/environment";

dayjs.extend(utc);
dayjs.extend(timezone);

/**
 * @param {string | Date | null | undefined} value
 * @returns {string}
 */
export function formatDate(value) {
  if (!value) return "—";
  return dayjs.utc(value).tz(env.locale.timezone).format(env.locale.dateFormat);
}

/**
 * @param {string | Date | null | undefined} value
 * @returns {string}
 */
export function formatDateTime(value) {
  if (!value) return "—";
  return dayjs
    .utc(value)
    .tz(env.locale.timezone)
    .format(env.locale.dateTimeFormat);
}

/**
 * Relative time, e.g. "4 minutes ago".
 *
 * Hand-rolled rather than pulling in dayjs/relativeTime: six branches of
 * arithmetic are cheaper than a plugin and a locale bundle.
 *
 * @param {string | Date | null | undefined} value
 * @returns {string}
 */
export function formatRelative(value) {
  if (!value) return "—";
  const then = dayjs.utc(value);
  const seconds = dayjs.utc().diff(then, "second");

  if (seconds < 0) return "just now";
  if (seconds < 60) return `${seconds}s ago`;
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  return formatDate(value);
}

/**
 * Truncate text at a word boundary.
 *
 * Breaking mid-word reads as corrupted data, which in a tool whose whole
 * claim is fidelity to source documents is a bad look.
 *
 * @param {string} text
 * @param {number} maxChars
 * @returns {string}
 */
export function truncate(text, maxChars) {
  const value = String(text ?? "");
  if (value.length <= maxChars) return value;
  const cut = value.slice(0, maxChars);
  const lastSpace = cut.lastIndexOf(" ");
  return `${lastSpace > maxChars * 0.6 ? cut.slice(0, lastSpace) : cut}…`;
}

/**
 * Collapse whitespace to a single line.
 *
 * Chunk text contains Markdown line breaks and table pipes. In a table
 * cell those render as ragged gaps, so previews are flattened.
 *
 * @param {string} text
 * @returns {string}
 */
export function flatten(text) {
  return String(text ?? "")
    .replace(/\s+/g, " ")
    .trim();
}

/**
 * Shorten a chunk id for display, keeping both informative halves.
 *
 * `1dfd4f8bf404:s0019` → `1dfd…:s0019`. The document prefix is a hash
 * and only needs to be recognisable; the suffix identifies the passage
 * and must stay intact.
 *
 * @param {string} chunkId
 * @returns {string}
 */
export function shortChunkId(chunkId) {
  const value = String(chunkId ?? "");
  const [doc, position] = value.split(":");
  if (!position) return value;
  return `${doc.slice(0, 4)}…:${position}`;
}

/**
 * Format a citation as a verifiable reference.
 *
 * `Synthetic Aml Cft Guidelines — §4.1 (p.17)`. This string is the whole
 * difference between an answer a compliance officer can check in ten
 * seconds and one they cannot check at all.
 *
 * @param {{ doc_title?: string, section?: string | null, page?: number | null }} citation
 * @returns {string}
 */
export function formatCitation(citation) {
  if (!citation) return "—";
  const parts = [citation.doc_title ?? "Unknown document"];
  if (citation.section) parts.push(`§${citation.section}`);
  if (citation.page !== null && citation.page !== undefined) {
    parts.push(`p.${citation.page}`);
  }
  return parts.join(" — ");
}

/**
 * Turn a snake_case key into a readable label.
 *
 * @param {string} key
 * @returns {string}
 */
export function humanise(key) {
  return String(key ?? "")
    .replace(/_/g, " ")
    .replace(/\bat\b/g, "@")
    .replace(/^\w/, (c) => c.toUpperCase());
}

/**
 * @param {number | null | undefined} value
 * @returns {string}
 */
export function formatCount(value) {
  if (!Number.isFinite(value)) return "—";
  return new Intl.NumberFormat("en-US").format(value);
}
