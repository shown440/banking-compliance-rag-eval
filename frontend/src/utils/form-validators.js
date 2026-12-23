/**
 * Shared Ant Design `Form` validators.
 *
 * Co-located here, not inlined at each call site. A validation rule
 * duplicated in three forms will be corrected in two of them.
 *
 * প্রতিটা form-এ আলাদা করে লেখা হয় না — তিন জায়গায় একই নিয়ম থাকলে
 * সংশোধন হবে দুই জায়গায়, আর তৃতীয়টা ভুল থেকে যাবে।
 */

/** Matches a chunk id: `1dfd4f8bf404:s0019`. */
export const CHUNK_ID_PATTERN = /^[0-9a-f]{12}:[frs]\d{4}$/;

/** Matches a document id: 12 lowercase hex characters. */
export const DOC_ID_PATTERN = /^[0-9a-f]{12}$/;

/**
 * Require a non-empty value.
 *
 * @param {string} label
 * @returns {import("antd").FormRule}
 */
export function required(label) {
  return { required: true, message: `${label} is required.` };
}

/**
 * Constrain length.
 *
 * @param {string} label
 * @param {number} min
 * @param {number} max
 * @returns {import("antd").FormRule}
 */
export function lengthBetween(label, min, max) {
  return {
    min,
    max,
    message: `${label} must be between ${min} and ${max} characters.`,
  };
}

/**
 * Validate an email address.
 *
 * @returns {import("antd").FormRule}
 */
export function email() {
  return { type: "email", message: "Enter a valid email address." };
}

/**
 * Password complexity, mirroring the backend's rule.
 *
 * Mirrored deliberately, and the backend remains the enforcement point.
 * This only spares the user a round trip; it is not a security control,
 * because anything checked only in the browser is not checked at all.
 *
 * @returns {import("antd").FormRule}
 */
export function passwordStrength() {
  return {
    validator: (_rule, value) => {
      if (!value) return Promise.resolve();
      const missing = [];
      if (value.length < 8) missing.push("at least 8 characters");
      if (!/[a-z]/.test(value)) missing.push("a lowercase letter");
      if (!/[A-Z]/.test(value)) missing.push("an uppercase letter");
      if (!/\d/.test(value)) missing.push("a digit");
      return missing.length === 0
        ? Promise.resolve()
        : Promise.reject(new Error(`Password needs ${missing.join(", ")}.`));
    },
  };
}

/**
 * Validate a list of chunk ids.
 *
 * Catches a mistyped label before it reaches the golden set, where it
 * would silently reduce recall and look like a retriever regression.
 *
 * @returns {import("antd").FormRule}
 */
export function chunkIdList() {
  return {
    validator: (_rule, value) => {
      if (!Array.isArray(value) || value.length === 0) return Promise.resolve();
      const malformed = value.filter(
        (id) => !CHUNK_ID_PATTERN.test(String(id))
      );
      return malformed.length === 0
        ? Promise.resolve()
        : Promise.reject(
            new Error(
              `Not valid chunk ids: ${malformed.join(", ")}. The format is 12 hex characters, a colon, a strategy letter and four digits — for example 1dfd4f8bf404:s0019.`
            )
          );
    },
  };
}

/**
 * A question must be answerable-with-labels, or explicitly unanswerable.
 *
 * This is the rule that keeps the golden set honest. An answerable
 * question with no labels contributes a guaranteed zero to recall, which
 * is indistinguishable from a retrieval failure.
 *
 * @param {import("antd").FormInstance} form
 * @returns {import("antd").FormRule}
 */
export function answerableNeedsLabels(form) {
  return {
    validator: () => {
      const isAnswerable = form.getFieldValue("is_answerable");
      const chunkIds = form.getFieldValue("relevant_chunk_ids") ?? [];
      const docIds = form.getFieldValue("relevant_doc_ids") ?? [];
      if (isAnswerable && chunkIds.length === 0 && docIds.length === 0) {
        return Promise.reject(
          new Error(
            "An answerable question needs at least one relevant chunk or document. Without labels it scores zero recall, which looks exactly like a retrieval failure."
          )
        );
      }
      return Promise.resolve();
    },
  };
}

/**
 * Positive integer within bounds.
 *
 * @param {string} label
 * @param {number} min
 * @param {number} max
 * @returns {import("antd").FormRule}
 */
export function integerBetween(label, min, max) {
  return {
    validator: (_rule, value) => {
      if (value === undefined || value === null || value === "") {
        return Promise.resolve();
      }
      const numeric = Number(value);
      if (!Number.isInteger(numeric) || numeric < min || numeric > max) {
        return Promise.reject(
          new Error(
            `${label} must be a whole number between ${min} and ${max}.`
          )
        );
      }
      return Promise.resolve();
    },
  };
}
