/**
 * Application entry point.
 *
 * Order matters: configuration is validated and brand tokens are written
 * BEFORE React mounts. So a misconfigured frontend fails visibly with a
 * readable message instead of rendering a working-looking page that
 * cannot reach its API, and the first painted frame already carries the
 * configured colours rather than flashing the fallbacks.
 *
 * ক্রম গুরুত্বপূর্ণ: React render হওয়ার আগেই config যাচাই আর brand token
 * বসানো হয় — তাই ভুল config থাকলে স্পষ্ট বার্তা আসে, আর প্রথম frame-ই
 * সঠিক রঙে আঁকা হয়।
 */
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import AppProviders from "@/app/providers/AppProviders";
import AppRoutes from "@/app/routes/AppRoutes";
import { applyBrandTokens } from "@/shared/config/branding";
import { assertEnvironment } from "@/shared/config/environment";

import "@/index.css";

/**
 * Render a configuration failure without React.
 *
 * If the environment is invalid, the providers themselves may not be able
 * to initialise, so the error cannot be shown through a React error
 * boundary. Plain DOM is the only thing guaranteed to work here.
 *
 * @param {Error} error
 * @returns {void}
 */
function renderStartupFailure(error) {
  const root = document.getElementById("root");
  if (!root) return;
  root.innerHTML = `
    <div style="font-family: system-ui, sans-serif; max-width: 42rem; margin: 4rem auto; padding: 0 1rem;">
      <h1 style="font-size: 1.25rem; margin-bottom: .5rem;">Configuration error</h1>
      <pre style="white-space: pre-wrap; background: #fef2f2; border: 1px solid #fecaca;
                  border-radius: 8px; padding: 1rem; font-size: .875rem; color: #991b1b;">${
                    error.message
                  }</pre>
      <p style="color: #475569; font-size: .875rem;">
        Edit <code>frontend/.env</code> and reload. The documented template is
        <code>frontend/.env.example</code>.
      </p>
    </div>`;
}

try {
  assertEnvironment();
  applyBrandTokens(document);

  createRoot(document.getElementById("root")).render(
    <StrictMode>
      <AppProviders>
        <AppRoutes />
      </AppProviders>
    </StrictMode>
  );
} catch (error) {
  renderStartupFailure(
    error instanceof Error ? error : new Error(String(error))
  );
}
