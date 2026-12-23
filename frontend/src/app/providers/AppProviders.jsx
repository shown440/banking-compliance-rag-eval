/**
 * Composes every provider, in the order they depend on each other.
 *
 * The nesting is not arbitrary:
 *
 *   ErrorBoundary     outermost, so a provider that throws during
 *                     initialisation still renders something
 *   QueryClient       data layer, needed by everything below
 *   Theme             supplies antd's ConfigProvider, which `message` and
 *                     `notification` need before anything calls them
 *   Auth              uses the API client, which the query layer shares
 *   Router            innermost, so navigation can read auth state
 *
 * nesting-এর ক্রম গুরুত্বপূর্ণ — Theme-এর ভেতরে antd-র ConfigProvider আছে,
 * যেটা `message` ব্যবহারের আগেই দরকার।
 */
import { QueryClientProvider } from "@tanstack/react-query";
import { App as AntdApp } from "antd";
import { Suspense, lazy } from "react";
import { BrowserRouter } from "react-router-dom";

import { AuthProvider } from "@/app/providers/AuthProvider";
import { ThemeProvider } from "@/app/providers/ThemeProvider";
import ErrorBoundary from "@/components/ErrorBoundary/ErrorBoundary";
import { queryClient } from "@/lib/query-client";
import { env } from "@/shared/config/environment";

// Devtools are loaded lazily and only when enabled, so they are absent
// from the production bundle rather than merely hidden in it.
const ReactQueryDevtools = env.features.devtools
  ? lazy(() =>
      import("@tanstack/react-query-devtools").then((module) => ({
        default: module.ReactQueryDevtools,
      }))
    )
  : null;

export function AppProviders({ children }) {
  return (
    <ErrorBoundary title="The application failed to start">
      <QueryClientProvider client={queryClient}>
        <ThemeProvider>
          {/* antd's App supplies the context that `message` and
              `notification` need. Without it they fall back to a
              detached root that ignores the theme. */}
          <AntdApp>
            <AuthProvider>
              <BrowserRouter>{children}</BrowserRouter>
            </AuthProvider>
          </AntdApp>
        </ThemeProvider>
        {ReactQueryDevtools ? (
          <Suspense fallback={null}>
            <ReactQueryDevtools initialIsOpen={false} />
          </Suspense>
        ) : null}
      </QueryClientProvider>
    </ErrorBoundary>
  );
}

export default AppProviders;
