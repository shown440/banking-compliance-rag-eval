/**
 * ESLint flat configuration.
 *
 * The import restrictions are the load-bearing rules here. Relative
 * `../../..` paths survive a file move by silently pointing somewhere
 * else, and a catch-all barrel file defeats code splitting by pulling a
 * whole feature into the bundle when one component was wanted.
 *
 * `no-floating-promise`-style discipline is handled by requiring
 * async/await rather than a plugin, and money handling is enforced by
 * review plus the tests in `src/utils/currency.test.js`.
 */
import js from "@eslint/js";
import globals from "globals";
import react from "eslint-plugin-react";
import reactHooks from "eslint-plugin-react-hooks";
import reactRefresh from "eslint-plugin-react-refresh";

export default [
  { ignores: ["dist", "coverage", "node_modules", "*.config.js"] },
  {
    files: ["src/**/*.{js,jsx}"],
    languageOptions: {
      ecmaVersion: 2023,
      sourceType: "module",
      globals: { ...globals.browser, ...globals.es2021 },
      parserOptions: {
        ecmaFeatures: { jsx: true },
      },
    },
    settings: { react: { version: "18.3" } },
    plugins: {
      react,
      "react-hooks": reactHooks,
      "react-refresh": reactRefresh,
    },
    rules: {
      ...js.configs.recommended.rules,
      ...react.configs.flat.recommended.rules,
      ...react.configs.flat["jsx-runtime"].rules,
      ...reactHooks.configs.recommended.rules,
      "react-refresh/only-export-components": [
        "warn",
        { allowConstantExport: true },
      ],

      // ── Imports ──
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            {
              group: ["./*", "../*"],
              message:
                "Use absolute '@/' imports. A relative path survives a file move by silently resolving somewhere else.",
            },
          ],
        },
      ],

      // ── Correctness ──
      eqeqeq: ["error", "always"],
      "no-var": "error",
      "prefer-const": "error",
      "no-param-reassign": ["error", { props: true }],
      "no-console": ["warn", { allow: ["warn", "error"] }],
      // An empty catch hides the failure it caught. Surface it or rethrow.
      "no-empty": ["error", { allowEmptyCatch: false }],
      "no-unused-vars": [
        "error",
        { argsIgnorePattern: "^_", varsIgnorePattern: "^_" },
      ],
      "prefer-template": "error",
      "object-shorthand": "error",

      // ── React ──
      "react/jsx-key": "error",
      "react/no-array-index-key": "warn",
      // defaultProps is deprecated for function components; ES defaults
      // in the signature are the supported form.
      "react/require-default-props": "off",
      "react/prop-types": "off",
      "react/self-closing-comp": "error",
      "react/jsx-no-useless-fragment": "warn",
    },
  },
  {
    // A React context provider that exports its own consumer hook is the
    // idiomatic pattern, and Fast Refresh handles it correctly when the
    // hook is named. Splitting `useAuth` away from `AuthProvider` to
    // satisfy a heuristic would make the code worse, so the allowance is
    // declared here instead.
    files: ["src/app/providers/*.jsx"],
    rules: {
      "react-refresh/only-export-components": [
        "warn",
        {
          allowConstantExport: true,
          allowExportNames: ["useAuth", "useTheme"],
        },
      ],
    },
  },
  {
    // Tests may use node globals and longer, descriptive names.
    files: ["src/**/*.test.{js,jsx}", "src/test/**/*.js"],
    languageOptions: { globals: { ...globals.node, ...globals.browser } },
    rules: { "no-restricted-imports": "off" },
  },
];
