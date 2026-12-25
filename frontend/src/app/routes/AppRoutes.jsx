/**
 * Route registry.
 *
 * Every screen is lazily loaded. The heaviest dependency in this
 * application is Recharts, which only the Evaluation and Ablation screens
 * need — code-splitting keeps it out of the bundle for someone who only
 * wants to ask a question.
 *
 * Feature flags are enforced here as well as in the menu, so a disabled
 * feature is genuinely unreachable rather than merely unlinked. A hidden
 * link is not access control.
 *
 * The role each screen needs is taken from `NAV_ITEMS`, the same list the
 * sidebar reads, so the menu and the router cannot disagree. Hiding the
 * link was not enough on its own: typing `/feedback` as a viewer used to
 * render the screen, whose first request came back 403, leaving a blank
 * panel and a console error where an explanation belonged. The API was
 * never at risk — it refuses on its own — but a person cannot act on a
 * blank screen.
 *
 * কোন স্ক্রিনে কোন role লাগে, সেটা `NAV_ITEMS` থেকেই আসে — sidebar আর
 * router আলাদা কথা বলতে পারে না। শুধু লিংক লুকানো যথেষ্ট ছিল না: viewer
 * সরাসরি `/feedback` লিখলে স্ক্রিন render হতো, প্রথম request 403 ফেরাত,
 * আর থেকে যেত একটা ফাঁকা পর্দা।
 *
 * প্রতিটা স্ক্রিন lazy-load করা — Recharts শুধু যে দুটো স্ক্রিনে দরকার,
 * সেখানেই লোড হয়। আর feature flag মেনুতে আর router-এ দুই জায়গায় মানা হয়,
 * কারণ লিংক লুকিয়ে রাখা মানে বন্ধ করা নয়।
 */
import { Spin } from "antd";
import { lazy } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "@/app/providers/AuthProvider";
import AppShell from "@/app/layouts/AppShell";
import RoleGuard from "@/components/RoleGuard/RoleGuard";
import { PATHS } from "@/config/application-paths";
import { NAV_ITEMS } from "@/config/navigation";
import { env } from "@/shared/config/environment";

const LoginPage = lazy(() => import("@/features/auth/LoginPage"));
const DashboardPage = lazy(() => import("@/features/dashboard/DashboardPage"));
const AskPage = lazy(() => import("@/features/ask/AskPage"));
const RetrievalLabPage = lazy(
  () => import("@/features/retrieval-lab/RetrievalLabPage")
);
const CorpusPage = lazy(() => import("@/features/corpus/CorpusPage"));
const GoldenSetPage = lazy(() => import("@/features/golden-set/GoldenSetPage"));
const FeedbackReviewPage = lazy(
  () => import("@/features/feedback/FeedbackReviewPage")
);
const EvaluationPage = lazy(
  () => import("@/features/evaluation/EvaluationPage")
);
const EvaluationRunPage = lazy(
  () => import("@/features/evaluation/EvaluationRunPage")
);
const AblationPage = lazy(() => import("@/features/ablation/AblationPage"));
const AuditPage = lazy(() => import("@/features/audit/AuditPage"));
const SettingsPage = lazy(() => import("@/features/settings/SettingsPage"));
const NotFoundPage = lazy(() => import("@/features/not-found/NotFoundPage"));

/**
 * Blocks unauthenticated access, and waits for the bootstrap first.
 *
 * The wait matters: on a reload the token is restored asynchronously from
 * the refresh cookie. Redirecting before that completes would bounce a
 * signed-in user to the login page on every refresh.
 */
/**
 * The minimum role each path needs, keyed by path.
 *
 * @type {Record<string, string>}
 */
const MINIMUM_ROLE = Object.fromEntries(
  NAV_ITEMS.map((item) => [item.path, item.minimumRole])
);

/**
 * Wrap a screen in the role requirement its menu entry declares.
 *
 * Defaults to `viewer` for paths with no menu entry, such as the
 * evaluation-run detail page, which is reached from a table rather than
 * from the sidebar and needs no more than the list it is opened from.
 *
 * @param {string} path
 * @param {React.ReactNode} element
 * @returns {React.ReactNode}
 */
function guarded(path, element) {
  return (
    <RoleGuard minimumRole={MINIMUM_ROLE[path] ?? "viewer"} showMessage>
      {element}
    </RoleGuard>
  );
}

function RequireAuth({ children }) {
  const { isAuthenticated, isBootstrapping } = useAuth();

  if (isBootstrapping) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spin size="large" tip="Restoring your session…" />
      </div>
    );
  }
  if (!isAuthenticated) {
    return <Navigate to={PATHS.login} replace />;
  }
  return children;
}

export function AppRoutes() {
  const { isAuthenticated } = useAuth();

  return (
    <Routes>
      <Route
        path={PATHS.login}
        element={
          isAuthenticated ? (
            <Navigate to={PATHS.dashboard} replace />
          ) : (
            <LoginPage />
          )
        }
      />

      <Route
        element={
          <RequireAuth>
            <AppShell />
          </RequireAuth>
        }
      >
        <Route index element={<DashboardPage />} />
        <Route path={PATHS.ask} element={guarded(PATHS.ask, <AskPage />)} />

        {env.features.retrievalLab ? (
          <Route
            path={PATHS.retrievalLab}
            element={guarded(PATHS.retrievalLab, <RetrievalLabPage />)}
          />
        ) : null}
        {env.features.corpusManager ? (
          <Route
            path={PATHS.corpus}
            element={guarded(PATHS.corpus, <CorpusPage />)}
          />
        ) : null}
        {env.features.goldenEditor ? (
          <Route
            path={PATHS.goldenSet}
            element={guarded(PATHS.goldenSet, <GoldenSetPage />)}
          />
        ) : null}
        {env.features.feedbackQueue ? (
          <Route
            path={PATHS.feedback}
            element={guarded(PATHS.feedback, <FeedbackReviewPage />)}
          />
        ) : null}
        {env.features.evaluation ? (
          <>
            <Route
              path={PATHS.evaluation}
              element={guarded(PATHS.evaluation, <EvaluationPage />)}
            />
            <Route
              path={PATHS.evaluationRun}
              element={guarded(PATHS.evaluationRun, <EvaluationRunPage />)}
            />
          </>
        ) : null}
        {env.features.ablation ? (
          <Route
            path={PATHS.ablation}
            element={guarded(PATHS.ablation, <AblationPage />)}
          />
        ) : null}
        {env.features.auditExplorer ? (
          <Route
            path={PATHS.audit}
            element={guarded(PATHS.audit, <AuditPage />)}
          />
        ) : null}

        <Route
          path={PATHS.settings}
          element={guarded(PATHS.settings, <SettingsPage />)}
        />
        <Route path={PATHS.notFound} element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export default AppRoutes;
