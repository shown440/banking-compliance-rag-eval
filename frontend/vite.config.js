/**
 * Vite configuration.
 *
 * The `@/` alias must stay in step with `jsconfig.json`. Vite resolves
 * imports at build time; jsconfig only teaches the editor. If they drift,
 * the editor shows a red squiggle on an import that builds perfectly, or
 * — far worse — autocompletes a path that then fails in CI.
 */
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    port: 5173,
    strictPort: true,
  },
  build: {
    outDir: "dist",
    sourcemap: true,
    // Set just above the current antd vendor chunk (~1.11 MB raw,
    // ~350 kB gzipped). Ant Design is large and that cost is accepted:
    // it is a vendor chunk, so it stays cached across deploys while
    // application code changes. The threshold is deliberately tight
    // rather than disabled, so UNEXPECTED growth — a heavy library that
    // stopped being lazily loaded — still surfaces as a warning.
    chunkSizeWarningLimit: 1150,
    rollupOptions: {
      output: {
        // Split so a change to application code does not invalidate the
        // cached vendor bundles on every deploy. Vite 8 bundles with
        // Rolldown, which replaced the `manualChunks` object with
        // `codeSplitting.groups`; the object form is now a hard error
        // rather than a warning, so this is the only supported spelling.
        //
        // Vite 8 Rolldown ব্যবহার করে — পুরোনো `manualChunks` object আর
        // চলে না, তাই এখন `codeSplitting.groups`.
        codeSplitting: {
          groups: [
            {
              name: "react",
              test: /node_modules\/(react|react-dom|react-router|react-router-dom)\//,
            },
            { name: "antd", test: /node_modules\/(antd|@ant-design)\// },
            { name: "charts", test: /node_modules\/recharts\// },
            { name: "query", test: /node_modules\/@tanstack\// },
          ],
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    // Unit tests only. `e2e/` is Playwright's, and collecting it here
    // fails with "did not expect test.describe() to be called" — which
    // looks like a broken suite rather than a misrouted one.
    //
    // e2e/ ফোল্ডারটা Playwright-এর, vitest-এর নয়।
    include: ["src/**/*.{test,spec}.{js,jsx}"],
    globals: true,
    setupFiles: ["./src/test/setup.js"],
    css: false,
    coverage: {
      provider: "v8",
      reporter: ["text", "html"],
      // Financial and metric logic is where a silent error is costly, so
      // that is where coverage is required rather than across the board.
      include: ["src/utils/**", "src/features/**/validators/**"],
    },
  },
});
