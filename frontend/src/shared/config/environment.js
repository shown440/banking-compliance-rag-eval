/**
 * The ONLY module that reads `import.meta.env`.
 *
 * Vite inlines `VITE_*` values into the bundle at build time, so every
 * value here is public and readable in devtools. That is fine — none of
 * them are secrets, and the backend `.env` is where secrets live.
 *
 * Validation happens once, at startup, and a missing required value
 * throws immediately. The alternative is `undefined` flowing into an
 * `axios` base URL and surfacing twenty minutes later as a CORS error
 * that points at the wrong problem entirely.
 *
 * শুধু এই একটা ফাইল `import.meta.env` পড়ে। কোনো component সরাসরি env
 * পড়ে না — তাই একটা ভেরিয়েবলের নাম বদলালে এক জায়গাতেই বদলাতে হয়।
 */

/**
 * @param {string} key
 * @param {string} [fallback]
 * @returns {string}
 */
function read(key, fallback = "") {
  const value = import.meta.env[key];
  return value === undefined || value === "" ? fallback : String(value);
}

/**
 * @param {string} key
 * @param {boolean} fallback
 * @returns {boolean}
 */
function readBool(key, fallback) {
  const value = import.meta.env[key];
  if (value === undefined || value === "") return fallback;
  return String(value).toLowerCase() === "true";
}

/**
 * @param {string} key
 * @param {number} fallback
 * @returns {number}
 */
function readNumber(key, fallback) {
  const value = Number(import.meta.env[key]);
  // `Number("")` is 0 and `Number(undefined)` is NaN, so both are
  // rejected explicitly rather than silently becoming a zero timeout.
  return Number.isFinite(value) && import.meta.env[key] !== ""
    ? value
    : fallback;
}

/**
 * Runtime configuration, read once and frozen.
 *
 * @typedef {Object} AppEnvironment
 * @property {string} apiBaseUrl
 * @property {string} apiPrefix
 * @property {number} apiTimeoutMs
 * @property {number} longTaskTimeoutMs
 * @property {number} idleTimeoutMinutes
 * @property {number} idleWarningMinutes
 * @property {Object} brand
 * @property {Object} locale
 * @property {Object} author
 * @property {Object} features
 */

/** @type {AppEnvironment} */
export const env = Object.freeze({
  // ── API ──
  apiBaseUrl: read("VITE_API_BASE_URL", "http://localhost:8000"),
  apiPrefix: read("VITE_API_V1_PREFIX", "/api/v1"),
  apiTimeoutMs: readNumber("VITE_API_TIMEOUT_MS", 45000),
  // Evaluation and ablation runs legitimately take minutes. They get
  // their own ceiling rather than inflating the timeout for every
  // ordinary request, which would mask a genuinely hung call.
  longTaskTimeoutMs: readNumber("VITE_API_LONG_TASK_TIMEOUT_MS", 900000),
  idleTimeoutMinutes: readNumber("VITE_IDLE_TIMEOUT_MINUTES", 30),
  idleWarningMinutes: readNumber("VITE_IDLE_WARNING_MINUTES", 2),

  // ── Branding ──
  brand: Object.freeze({
    appName: read("VITE_APP_NAME", "ClauseLens"),
    appLongName: read(
      "VITE_APP_LONG_NAME",
      "ClauseLens — Banking Compliance RAG"
    ),
    appShortName: read("VITE_APP_SHORT_NAME", "ClauseLens"),
    tagline: read(
      "VITE_APP_TAGLINE",
      "Every answer cites its source, or says it does not know."
    ),
    logoGlyph: read("VITE_BRAND_LOGO_GLYPH", "CL"),
    orgName: read("VITE_ORG_NAME", "Demo Financial Institution"),
    orgShortName: read("VITE_ORG_SHORT_NAME", "DFI"),
    primary: read("VITE_BRAND_PRIMARY", "#0D9488"),
    primaryHover: read("VITE_BRAND_PRIMARY_HOVER", "#14B8A6"),
    accent: read("VITE_BRAND_ACCENT", "#6366F1"),
    radiusPx: readNumber("VITE_BRAND_RADIUS_PX", 12),
    fontSans: read("VITE_BRAND_FONT_SANS", "Space Grotesk"),
    fontMono: read("VITE_BRAND_FONT_MONO", "JetBrains Mono"),
    themeMode: read("VITE_DEFAULT_THEME_MODE", "system"),
  }),

  // ── Metric and provenance colours ──
  metric: Object.freeze({
    poor: read("VITE_METRIC_POOR_COLOR", "#DC2626"),
    fair: read("VITE_METRIC_FAIR_COLOR", "#D97706"),
    good: read("VITE_METRIC_GOOD_COLOR", "#0D9488"),
    excellent: read("VITE_METRIC_EXCELLENT_COLOR", "#15803D"),
    fairMin: readNumber("VITE_METRIC_FAIR_MIN", 0.5),
    goodMin: readNumber("VITE_METRIC_GOOD_MIN", 0.7),
    excellentMin: readNumber("VITE_METRIC_EXCELLENT_MIN", 0.85),
    precision: readNumber("VITE_METRIC_PRECISION", 3),
  }),

  found: Object.freeze({
    dense: read("VITE_COLOR_DENSE", "#6366F1"),
    sparse: read("VITE_COLOR_SPARSE", "#D97706"),
    both: read("VITE_COLOR_BOTH", "#0D9488"),
    abstain: read("VITE_COLOR_ABSTAIN", "#78716C"),
  }),

  status: Object.freeze({
    success: read("VITE_COLOR_SUCCESS", "#15803D"),
    warning: read("VITE_COLOR_WARNING", "#D97706"),
    error: read("VITE_COLOR_ERROR", "#DC2626"),
    info: read("VITE_COLOR_INFO", "#0284C7"),
  }),

  // ── Locale ──
  locale: Object.freeze({
    language: read("VITE_DEFAULT_LOCALE", "en"),
    currencyCode: read("VITE_CURRENCY_CODE", "BDT"),
    currencySymbol: read("VITE_CURRENCY_SYMBOL", "৳"),
    useLakhCroreGrouping: readBool("VITE_USE_LAKH_CRORE_GROUPING", true),
    timezone: read("VITE_DISPLAY_TIMEZONE", "Asia/Dhaka"),
    dateFormat: read("VITE_DATE_FORMAT", "DD MMM YYYY"),
    dateTimeFormat: read("VITE_DATETIME_FORMAT", "DD MMM YYYY, HH:mm"),
  }),

  // ── Author / portfolio ──
  author: Object.freeze({
    name: read("VITE_AUTHOR_NAME", "MD Shifullah"),
    githubUrl: read("VITE_AUTHOR_GITHUB_URL", "https://github.com/shown440"),
    linkedinUrl: read(
      "VITE_AUTHOR_LINKEDIN_URL",
      "https://www.linkedin.com/in/shown440/"
    ),
    repoUrl: read(
      "VITE_REPO_URL",
      "https://github.com/shown440/banking-compliance-rag-eval"
    ),
  }),

  // ── Feature flags ──
  features: Object.freeze({
    showSyntheticBanner: readBool("VITE_SHOW_SYNTHETIC_DATA_BANNER", true),
    retrievalLab: readBool("VITE_ENABLE_RETRIEVAL_LAB", true),
    evaluation: readBool("VITE_ENABLE_EVALUATION", true),
    ablation: readBool("VITE_ENABLE_ABLATION", true),
    goldenEditor: readBool("VITE_ENABLE_GOLDEN_EDITOR", true),
    feedbackQueue: readBool("VITE_ENABLE_FEEDBACK_QUEUE", true),
    corpusManager: readBool("VITE_ENABLE_CORPUS_MANAGER", true),
    auditExplorer: readBool("VITE_ENABLE_AUDIT_EXPLORER", true),
    devtools: readBool("VITE_ENABLE_DEVTOOLS", import.meta.env.DEV === true),
  }),

  // ── Tables ──
  table: Object.freeze({
    pageSize: readNumber("VITE_TABLE_PAGE_SIZE", 25),
    virtualThreshold: readNumber("VITE_TABLE_VIRTUAL_THRESHOLD", 100),
    chunkPreviewChars: readNumber("VITE_CHUNK_PREVIEW_CHARS", 320),
  }),

  isDev: import.meta.env.DEV === true,
});

/**
 * Validate configuration at startup.
 *
 * Throwing here is deliberate: a misconfigured frontend should fail
 * visibly on load, not produce a working-looking page that cannot talk to
 * its API. The error is rendered by the root error boundary.
 *
 * @throws {Error} when a required value is missing or malformed
 */
export function assertEnvironment() {
  const problems = [];

  if (!env.apiBaseUrl.startsWith("http")) {
    problems.push(
      `VITE_API_BASE_URL must be an absolute URL, received "${env.apiBaseUrl}"`
    );
  }
  if (!env.apiPrefix.startsWith("/")) {
    problems.push(`VITE_API_V1_PREFIX must start with "/"`);
  }
  if (env.apiTimeoutMs < 1000) {
    problems.push("VITE_API_TIMEOUT_MS must be at least 1000");
  }
  if (
    !(env.metric.fairMin < env.metric.goodMin) ||
    !(env.metric.goodMin < env.metric.excellentMin)
  ) {
    problems.push(
      "VITE_METRIC_FAIR_MIN < VITE_METRIC_GOOD_MIN < VITE_METRIC_EXCELLENT_MIN must hold"
    );
  }

  if (problems.length > 0) {
    throw new Error(
      `Frontend configuration is invalid:\n  - ${problems.join("\n  - ")}\n\nFix frontend/.env and reload.`
    );
  }
}

/** Full API base, e.g. `http://localhost:8000/api/v1`. */
export const apiRoot = `${env.apiBaseUrl.replace(/\/$/, "")}${env.apiPrefix}`;
