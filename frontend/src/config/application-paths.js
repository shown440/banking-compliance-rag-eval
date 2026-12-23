/**
 * Every route path, as a named constant.
 *
 * Nothing in the application writes a route as a string literal. A typo
 * in a literal is a silent dead link that only a human clicking around
 * will find; a typo in an imported constant is a build error.
 *
 * কোথাও route-এর string সরাসরি লেখা হয় না — literal-এ টাইপো হলে শুধু
 * মানুষ ক্লিক করে ধরতে পারে, constant-এ হলে build-ই ভাঙে।
 */

export const PATHS = Object.freeze({
  login: "/login",
  dashboard: "/",
  ask: "/ask",
  retrievalLab: "/retrieval-lab",
  corpus: "/corpus",
  goldenSet: "/golden-set",
  feedback: "/feedback",
  evaluation: "/evaluation",
  evaluationRun: "/evaluation/runs/:runId",
  ablation: "/ablation",
  audit: "/audit",
  settings: "/settings",
  notFound: "*",
});

/**
 * Build the detail path for one evaluation run.
 *
 * @param {string} runId
 * @returns {string}
 */
export function evaluationRunPath(runId) {
  return `/evaluation/runs/${encodeURIComponent(runId)}`;
}
