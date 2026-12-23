/**
 * One render helper, so a component test exercises the real providers.
 *
 * Mounting a screen without its providers tests a component that does not
 * exist in the running app: antd reads theme tokens from context, TanStack
 * Query throws without a client, and anything with a link needs a router.
 * Each test re-creating that stack would drift, and the drift would show
 * up as a failure in one file and a pass in another for the same bug.
 *
 * Retries are off and the cache is fresh per render. A retrying query in a
 * test turns an assertion failure into a timeout, which hides the reason.
 *
 * প্রতিটা টেস্ট নিজে provider সাজালে একেকটা একেক রকম হয়ে যায় — তাই একটাই
 * helper। Retry বন্ধ, কারণ retry থাকলে ব্যর্থতা timeout হয়ে আসে আর আসল
 * কারণটা ঢাকা পড়ে।
 */
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render } from "@testing-library/react";
import { App as AntApp, ConfigProvider } from "antd";
import { MemoryRouter } from "react-router-dom";

/** A client with retries disabled and no shared cache. */
export function makeTestQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: { retry: false, gcTime: 0, staleTime: 0 },
      mutations: { retry: false },
    },
    // Without this, an expected error logs a red wall of text per test.
    logger: { log: () => {}, warn: () => {}, error: () => {} },
  });
}

/**
 * Render `ui` inside the provider stack the application uses.
 *
 * @param {React.ReactNode} ui
 * @param {{ route?: string, queryClient?: QueryClient }} [options]
 */
export function renderWithProviders(ui, options = {}) {
  const { route = "/", queryClient = makeTestQueryClient() } = options;
  const result = render(
    <QueryClientProvider client={queryClient}>
      <ConfigProvider>
        <AntApp>
          {/* The future flags silence v7 upgrade warnings that would
              otherwise print twice per test and bury real output. */}
          <MemoryRouter
            initialEntries={[route]}
            future={{ v7_startTransition: true, v7_relativeSplatPath: true }}
          >
            {ui}
          </MemoryRouter>
        </AntApp>
      </ConfigProvider>
    </QueryClientProvider>
  );
  return { ...result, queryClient };
}

// Named re-exports rather than `export *`: the lint rule cannot verify a
// star export, and the three helpers below are all any test needs.
export {
  screen,
  waitFor,
  within,
  fireEvent,
  act,
} from "@testing-library/react";
