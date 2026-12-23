/**
 * Authentication state, session bootstrap and idle logout.
 *
 * Three behaviours worth understanding:
 *
 * **Bootstrap on load.** The access token lives in memory only, so a page
 * reload loses it. On mount this calls `/auth/refresh`, which succeeds if
 * the HttpOnly cookie is still valid. The user therefore stays signed in
 * across reloads without the token ever touching `localStorage`, where an
 * XSS payload could read it.
 *
 * **Idle logout.** Thirty minutes of no interaction signs the user out,
 * with a warning two minutes before. A compliance tool left open on an
 * unattended screen is a real exposure, not a hypothetical one.
 *
 * **Session-expired event.** The API client dispatches an event when a
 * refresh fails. Handling it here, rather than in the client, keeps the
 * HTTP layer free of any dependency on React or the router.
 *
 * টোকেন শুধু মেমোরিতে থাকে — reload-এ হারায়, তারপর HttpOnly cookie দিয়ে
 * আবার নেওয়া হয়। তাই localStorage-এ টোকেন রাখার দরকারই পড়ে না।
 */
import { message } from "antd";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import {
  SESSION_EXPIRED_EVENT,
  clearAccessToken,
  post,
  setAccessToken,
} from "@/lib/api-client";
import { env } from "@/shared/config/environment";

/**
 * @typedef {Object} AuthUser
 * @property {string} id
 * @property {string} email
 * @property {string} full_name
 * @property {string} role
 * @property {boolean} is_active
 */

const AuthContext = createContext(null);

/** Events that count as user activity for the idle timer. */
const ACTIVITY_EVENTS = ["mousedown", "keydown", "scroll", "touchstart"];

export function AuthProvider({ children }) {
  /** @type {[AuthUser | null, Function]} */
  const [user, setUser] = useState(null);
  const [isBootstrapping, setIsBootstrapping] = useState(true);
  const [idleWarning, setIdleWarning] = useState(false);

  const idleTimerRef = useRef(null);
  const warningTimerRef = useRef(null);

  const signOutLocally = useCallback(() => {
    clearAccessToken();
    setUser(null);
    setIdleWarning(false);
  }, []);

  // ── Login / logout ──────────────────────────────────────────────

  const login = useCallback(async (email, password) => {
    const data = await post("/auth/login", { email, password });
    setAccessToken(data.access_token);
    setUser(data.user);
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await post("/auth/logout");
    } catch {
      // A failed logout call still means the user intends to be signed
      // out locally. The refresh token expires on its own, and leaving
      // them apparently signed in would be the worse outcome.
    }
    signOutLocally();
  }, [signOutLocally]);

  // ── Idle timer ──────────────────────────────────────────────────

  const resetIdleTimer = useCallback(() => {
    window.clearTimeout(idleTimerRef.current);
    window.clearTimeout(warningTimerRef.current);
    setIdleWarning(false);

    if (!user) return;

    const timeoutMs = env.idleTimeoutMinutes * 60_000;
    const warningMs = Math.max(
      timeoutMs - env.idleWarningMinutes * 60_000,
      1000
    );

    warningTimerRef.current = window.setTimeout(() => {
      setIdleWarning(true);
      message.warning(
        `You will be signed out in ${env.idleWarningMinutes} minute(s) due to inactivity.`,
        env.idleWarningMinutes * 60
      );
    }, warningMs);

    idleTimerRef.current = window.setTimeout(() => {
      message.info("Signed out after a period of inactivity.");
      void logout();
    }, timeoutMs);
  }, [user, logout]);

  useEffect(() => {
    if (!user) return undefined;
    resetIdleTimer();
    ACTIVITY_EVENTS.forEach((eventName) => {
      window.addEventListener(eventName, resetIdleTimer, { passive: true });
    });
    return () => {
      ACTIVITY_EVENTS.forEach((eventName) => {
        window.removeEventListener(eventName, resetIdleTimer);
      });
      window.clearTimeout(idleTimerRef.current);
      window.clearTimeout(warningTimerRef.current);
    };
  }, [user, resetIdleTimer]);

  // ── Bootstrap ───────────────────────────────────────────────────

  useEffect(() => {
    let cancelled = false;

    async function restoreSession() {
      try {
        const data = await post("/auth/refresh");
        if (cancelled) return;
        setAccessToken(data.access_token);
        setUser(data.user);
      } catch {
        // No valid cookie — a first visit or an expired session. Not an
        // error worth surfacing; the login screen is the correct result.
        if (!cancelled) signOutLocally();
      } finally {
        if (!cancelled) setIsBootstrapping(false);
      }
    }

    void restoreSession();
    return () => {
      cancelled = true;
    };
  }, [signOutLocally]);

  // ── Session expiry from the API client ──────────────────────────

  useEffect(() => {
    function handleExpiry() {
      signOutLocally();
      message.warning("Your session expired. Please sign in again.");
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpiry);
    return () =>
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpiry);
  }, [signOutLocally]);

  const value = useMemo(
    () => ({
      user,
      isAuthenticated: Boolean(user),
      isBootstrapping,
      idleWarning,
      login,
      logout,
      resetIdleTimer,
    }),
    [user, isBootstrapping, idleWarning, login, logout, resetIdleTimer]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/**
 * @returns {{
 *   user: AuthUser | null,
 *   isAuthenticated: boolean,
 *   isBootstrapping: boolean,
 *   idleWarning: boolean,
 *   login: (email: string, password: string) => Promise<AuthUser>,
 *   logout: () => Promise<void>,
 *   resetIdleTimer: () => void,
 * }}
 */
export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside <AuthProvider>.");
  }
  return context;
}
