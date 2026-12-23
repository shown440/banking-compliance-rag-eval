/**
 * Theme: Ant Design tokens, CSS custom properties, light/dark.
 *
 * One source of truth — `env.brand` — feeds both Ant Design's token
 * system and the CSS variables Tailwind's theme references. That is what
 * makes the README's claim literal: change `VITE_BRAND_PRIMARY` and
 * buttons, tables, modals, charts and the favicon all follow.
 *
 * The chosen mode is remembered in `localStorage`. That is a per-viewer
 * convenience with no consequence if it is lost, which is exactly the
 * kind of state browser storage is for.
 *
 * এক জায়গা থেকে antd token আর CSS variable দুটোই আসে — তাই `.env`-এ রং
 * বদলালে পুরো UI বদলায়, কোড ছুঁতে হয় না।
 */
import { ConfigProvider, theme as antdTheme } from "antd";
import enUS from "antd/locale/en_US";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import { applyBrandTokens, buildAntdTheme } from "@/shared/config/branding";
import { env } from "@/shared/config/environment";

const ThemeContext = createContext(null);
const STORAGE_KEY = "clauselens:theme-mode";

/**
 * Read the stored preference.
 *
 * Wrapped in try/catch because `localStorage` throws in a private window
 * with site data blocked, and a theme preference must never be the reason
 * an application fails to start.
 *
 * @returns {"light" | "dark" | "system"}
 */
function readStoredMode() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === "light" || stored === "dark" || stored === "system") {
      return stored;
    }
  } catch {
    // Storage unavailable — fall through to the configured default.
  }
  return /** @type {"light" | "dark" | "system"} */ (env.brand.themeMode);
}

export function ThemeProvider({ children }) {
  const [mode, setMode] = useState(readStoredMode);
  const [systemPrefersDark, setSystemPrefersDark] = useState(
    () =>
      typeof window !== "undefined" &&
      window.matchMedia?.("(prefers-color-scheme: dark)").matches === true
  );

  // Track the OS preference so "system" stays live rather than being
  // sampled once at load.
  useEffect(() => {
    const query = window.matchMedia?.("(prefers-color-scheme: dark)");
    if (!query) return undefined;
    const handler = (event) => setSystemPrefersDark(event.matches);
    query.addEventListener("change", handler);
    return () => query.removeEventListener("change", handler);
  }, []);

  const isDark = mode === "dark" || (mode === "system" && systemPrefersDark);

  // Brand tokens are written before paint, so the first frame already has
  // the right colours instead of flashing the fallbacks.
  useEffect(() => {
    applyBrandTokens(document);
    const root = document.documentElement;
    root.setAttribute("data-theme", isDark ? "dark" : "light");
    root.style.setProperty("--text-ink", isDark ? "#f1f5f9" : "#0f172a");
    root.style.setProperty("--text-slate", isDark ? "#94a3b8" : "#475569");
    root.style.setProperty("--bg-soft", isDark ? "#1f2937" : "#f8fafc");
    root.style.setProperty("--border-line", isDark ? "#334155" : "#e2e8f0");
    root.style.colorScheme = isDark ? "dark" : "light";
  }, [isDark]);

  const changeMode = useCallback((next) => {
    setMode(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // Not persisting a theme choice is a cosmetic loss, not a failure.
    }
  }, []);

  const antdConfig = useMemo(
    () => ({
      ...buildAntdTheme(isDark),
      algorithm: isDark ? antdTheme.darkAlgorithm : antdTheme.defaultAlgorithm,
    }),
    [isDark]
  );

  const value = useMemo(
    () => ({ mode, isDark, setMode: changeMode }),
    [mode, isDark, changeMode]
  );

  return (
    <ThemeContext.Provider value={value}>
      <ConfigProvider theme={antdConfig} locale={enUS}>
        {children}
      </ConfigProvider>
    </ThemeContext.Provider>
  );
}

/**
 * @returns {{ mode: string, isDark: boolean, setMode: (m: string) => void }}
 */
export function useTheme() {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error("useTheme must be used inside <ThemeProvider>.");
  }
  return context;
}
