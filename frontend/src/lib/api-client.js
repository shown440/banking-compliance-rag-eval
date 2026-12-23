/**
 * The single HTTP client. Every API call goes through this module.
 *
 * Responsibilities, each of which exists because the alternative is a bug
 * repeated in twenty places:
 *
 *   • **Token handling in one place.** No component ever reads the access
 *     token, and nothing reads `localStorage` for it. The token lives in
 *     a module-scoped variable, so an XSS payload cannot simply read it
 *     out of storage.
 *   • **One refresh, not N.** When a 401 arrives, the first failing
 *     request triggers a refresh and every other in-flight request waits
 *     on that same promise. Without this, ten parallel requests on a
 *     stale token fire ten refreshes, nine of which present an
 *     already-rotated token and trip the reuse detector — logging the
 *     user out for being logged in.
 *   • **Normalised errors.** Every failure becomes an `ApiError` with the
 *     backend's stable `code`, so the UI branches on a code and never on
 *     an English sentence.
 *
 * টোকেন কোনো component পড়ে না, localStorage-এও থাকে না — module-এর
 * ভেতরে থাকে, তাই XSS হলেও সরাসরি পড়া যায় না।
 */
import axios from "axios";

import { apiRoot, env } from "@/shared/config/environment";

/**
 * A normalised API failure.
 *
 * @typedef {Object} ApiErrorShape
 * @property {string} code      Stable machine-readable code from the backend
 * @property {string} message   Human-readable message
 * @property {Object} details   Extra context (field errors, retry hints)
 * @property {number} status    HTTP status
 * @property {string} requestId Correlation id, for matching to server logs
 */

export class ApiError extends Error {
  /**
   * @param {ApiErrorShape} shape
   */
  constructor({ code, message, details, status, requestId }) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.details = details ?? {};
    this.status = status;
    this.requestId = requestId;
  }

  /** True when retrying could plausibly succeed. */
  get isRetryable() {
    return this.status >= 500 || this.status === 429;
  }

  /** Field-keyed validation errors, for `form.setFields`. */
  get fieldErrors() {
    return this.details?.fields ?? null;
  }
}

/** Dispatched when the session cannot be recovered. */
export const SESSION_EXPIRED_EVENT = "auth:session-expired";

// ── Token state ───────────────────────────────────────────────────────
// Module-scoped, deliberately NOT in localStorage. The trade-off is
// explicit: the token is lost on a full page reload, and the app
// recovers by calling /auth/refresh against the HttpOnly cookie, which
// JavaScript cannot read. That is the right side of the trade.

/** @type {string | null} */
let accessToken = null;
/** @type {Promise<string> | null} */
let refreshInFlight = null;

/**
 * @param {string | null} token
 * @returns {void}
 */
export function setAccessToken(token) {
  accessToken = token;
}

/** @returns {string | null} */
export function getAccessToken() {
  return accessToken;
}

/** @returns {void} */
export function clearAccessToken() {
  accessToken = null;
  refreshInFlight = null;
}

// ── Client ────────────────────────────────────────────────────────────

export const apiClient = axios.create({
  baseURL: apiRoot,
  timeout: env.apiTimeoutMs,
  // Required so the browser sends the HttpOnly refresh cookie. It is also
  // why the backend refuses a wildcard CORS origin: browsers forbid
  // credentials with `*`, and the resulting failure is silent.
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

/**
 * A second client for long operations (evaluation, ablation).
 *
 * Separate instance rather than a per-call timeout override, so a route
 * cannot accidentally give an ordinary request a fifteen-minute ceiling
 * and turn a hung call into a frozen page.
 */
export const longTaskClient = axios.create({
  baseURL: apiRoot,
  timeout: env.longTaskTimeoutMs,
  withCredentials: true,
  headers: { "Content-Type": "application/json" },
});

/**
 * @param {import("axios").AxiosInstance} client
 * @returns {void}
 */
function attachRequestInterceptor(client) {
  client.interceptors.request.use((config) => {
    if (accessToken) {
      // Mutating the config object IS axios's documented interceptor
      // contract — a returned copy is not applied to the request.
      // eslint-disable-next-line no-param-reassign
      config.headers.Authorization = `Bearer ${accessToken}`;
    }
    return config;
  });
}

/**
 * Convert any axios failure into an `ApiError`.
 *
 * @param {unknown} error
 * @returns {ApiError}
 */
function toApiError(error) {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? 0;
    const body = error.response?.data;

    if (body && typeof body === "object" && "code" in body) {
      return new ApiError({
        code: String(body.code),
        message: String(body.message ?? error.message),
        details: body.details ?? {},
        status,
        requestId: String(body.request_id ?? "-"),
      });
    }

    if (error.code === "ECONNABORTED") {
      return new ApiError({
        code: "timeout",
        message:
          "The request timed out. A local language model can be slow on CPU — try again, or check that the API is running.",
        details: {},
        status: 0,
        requestId: "-",
      });
    }

    if (!error.response) {
      return new ApiError({
        code: "network_error",
        message: `Cannot reach the API at ${apiRoot}. Is the backend running?`,
        details: {},
        status: 0,
        requestId: "-",
      });
    }

    return new ApiError({
      code: "http_error",
      message: error.message,
      details: {},
      status,
      requestId: "-",
    });
  }

  return new ApiError({
    code: "unknown_error",
    message: error instanceof Error ? error.message : String(error),
    details: {},
    status: 0,
    requestId: "-",
  });
}

/**
 * Exchange the refresh cookie for a new access token.
 *
 * Uses a bare axios call rather than `apiClient`, so a 401 on the refresh
 * endpoint itself cannot re-enter the response interceptor and recurse.
 *
 * @returns {Promise<string>}
 */
async function refreshAccessToken() {
  const response = await axios.post(
    `${apiRoot}/auth/refresh`,
    {},
    { withCredentials: true, timeout: env.apiTimeoutMs }
  );
  const token = response.data?.access_token;
  if (!token) {
    throw new Error("The refresh response contained no access token.");
  }
  setAccessToken(token);
  return token;
}

/**
 * @param {import("axios").AxiosInstance} client
 * @returns {void}
 */
function attachResponseInterceptor(client) {
  client.interceptors.response.use(
    (response) => response,
    async (error) => {
      const original = error.config;
      const status = error.response?.status;
      const isAuthEndpoint = String(original?.url ?? "").includes("/auth/");

      // Refresh once, on the first 401, and only for a request that has
      // not already been retried. `_retried` prevents an infinite loop
      // when the refreshed token is itself rejected.
      if (status === 401 && original && !original._retried && !isAuthEndpoint) {
        original._retried = true;
        try {
          // Every concurrent 401 awaits the SAME promise. Firing one
          // refresh per failed request would present an already-rotated
          // token and trip the backend's reuse detector, which revokes
          // the whole session.
          refreshInFlight = refreshInFlight ?? refreshAccessToken();
          const token = await refreshInFlight;
          refreshInFlight = null;
          original.headers.Authorization = `Bearer ${token}`;
          return client.request(original);
        } catch (refreshError) {
          refreshInFlight = null;
          clearAccessToken();
          // The shell listens for this and routes to the login page. An
          // event rather than a direct navigation, because this module
          // must not depend on the router.
          window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT));
          throw toApiError(refreshError);
        }
      }

      throw toApiError(error);
    }
  );
}

attachRequestInterceptor(apiClient);
attachRequestInterceptor(longTaskClient);
attachResponseInterceptor(apiClient);
attachResponseInterceptor(longTaskClient);

/**
 * GET helper that forwards TanStack Query's abort signal.
 *
 * Passing the signal is what makes a navigation away from a page actually
 * cancel its in-flight requests, instead of leaving them to resolve into
 * an unmounted component.
 *
 * @template T
 * @param {string} url
 * @param {{ signal?: AbortSignal, params?: Object }} [options]
 * @returns {Promise<T>}
 */
export async function get(url, { signal, params } = {}) {
  const response = await apiClient.get(url, { signal, params });
  return response.data;
}

/**
 * @template T
 * @param {string} url
 * @param {unknown} [body]
 * @param {{ signal?: AbortSignal, long?: boolean }} [options]
 * @returns {Promise<T>}
 */
export async function post(url, body, { signal, long = false } = {}) {
  const client = long ? longTaskClient : apiClient;
  const response = await client.post(url, body, { signal });
  return response.data;
}

/**
 * Upload one file as multipart/form-data.
 *
 * A separate helper rather than a flag on `post`, because the
 * Content-Type must be UNSET for the browser to add the multipart
 * boundary. Both clients default to application/json, and sending that
 * header with a FormData body produces a 422 from the server with no
 * indication that the body was never parsed.
 *
 * আলাদা helper — কারণ multipart-এ Content-Type ব্রাউজারকেই বসাতে দিতে হয়
 * (boundary সহ)। json header পাঠালে সার্ভার body পড়তেই পারে না।
 *
 * @template T
 * @param {string} url
 * @param {File} file
 * @param {{ field?: string, signal?: AbortSignal, onProgress?: (percent: number) => void }} [options]
 * @returns {Promise<T>}
 */
export async function upload(
  url,
  file,
  { field = "file", signal, onProgress } = {}
) {
  const form = new FormData();
  form.append(field, file);

  const response = await longTaskClient.post(url, form, {
    signal,
    // Undefined, not an empty string: axios deletes the key, which is
    // what lets it set the boundary.
    headers: { "Content-Type": undefined },
    onUploadProgress: onProgress
      ? (event) =>
          onProgress(
            event.total ? Math.round((event.loaded / event.total) * 100) : 0
          )
      : undefined,
  });
  return response.data;
}

/**
 * @template T
 * @param {string} url
 * @param {unknown} [body]
 * @param {{ signal?: AbortSignal }} [options]
 * @returns {Promise<T>}
 */
export async function put(url, body, { signal } = {}) {
  const response = await apiClient.put(url, body, { signal });
  return response.data;
}

/**
 * @template T
 * @param {string} url
 * @param {unknown} [body]
 * @param {{ signal?: AbortSignal }} [options]
 * @returns {Promise<T>}
 */
export async function patch(url, body, { signal } = {}) {
  const response = await apiClient.patch(url, body, { signal });
  return response.data;
}

/**
 * @param {string} url
 * @param {{ signal?: AbortSignal }} [options]
 * @returns {Promise<void>}
 */
export async function del(url, { signal } = {}) {
  await apiClient.delete(url, { signal });
}

/**
 * Read a server-sent event stream from a POST endpoint.
 *
 * `fetch` rather than `EventSource` for one hard reason: `EventSource`
 * cannot set an `Authorization` header and cannot POST. The alternatives
 * are a token in the query string — which lands in every access log and
 * proxy cache — or this. The token is a bearer credential; it does not
 * belong in a URL.
 *
 * `EventSource` ব্যবহার করা যায় না: সে Authorization header পাঠাতে পারে না।
 * তাহলে token URL-এ দিতে হতো, আর সেটা access log-এ থেকে যায়।
 *
 * A 401 is retried once against a refreshed token, matching the axios
 * path — without it, an expired token would end a streamed answer with a
 * session-expired error while every other request on the page recovered
 * silently.
 *
 * @param {string} url
 * @param {Object} body
 * @param {{ onEvent: (event: string, data: Object) => void, signal?: AbortSignal }} options
 * @returns {Promise<void>} Resolves when the stream ends.
 */
export async function streamEvents(url, body, { onEvent, signal }) {
  /** @param {string} token */
  const open = (token) =>
    fetch(`${apiRoot}${url}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body),
      credentials: "include",
      signal,
    });

  let response = await open(accessToken);

  if (response.status === 401) {
    try {
      refreshInFlight = refreshInFlight ?? refreshAccessToken();
      const token = await refreshInFlight;
      refreshInFlight = null;
      response = await open(token);
    } catch (refreshError) {
      refreshInFlight = null;
      clearAccessToken();
      window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT));
      throw toApiError(refreshError);
    }
  }

  if (!response.ok) {
    // The error envelope is JSON even on a streaming endpoint, because
    // the failure happens before the stream starts.
    let payload = {};
    try {
      payload = await response.json();
    } catch {
      payload = {};
    }
    throw new ApiError({
      code: String(payload.code ?? "http_error"),
      message: String(
        payload.message ?? `The request failed (${response.status}).`
      ),
      details: payload.details ?? {},
      status: response.status,
      requestId: String(payload.request_id ?? "-"),
    });
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  // Frames are separated by a blank line, and a single read can deliver
  // half a frame or several at once. Parsing per read rather than per
  // frame is the classic bug here: it truncates a long `answer` payload,
  // which is exactly the payload that matters.
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let split = buffer.indexOf("\n\n");
    while (split !== -1) {
      const frame = buffer.slice(0, split);
      buffer = buffer.slice(split + 2);
      split = buffer.indexOf("\n\n");

      let name = "message";
      const dataLines = [];
      for (const line of frame.split("\n")) {
        if (line.startsWith("event: ")) name = line.slice(7).trim();
        else if (line.startsWith("data: ")) dataLines.push(line.slice(6));
      }
      if (dataLines.length === 0) continue;
      try {
        onEvent(name, JSON.parse(dataLines.join("\n")));
      } catch {
        // One unparseable frame must not discard the answer that has
        // already arrived.
      }
    }
  }
}
