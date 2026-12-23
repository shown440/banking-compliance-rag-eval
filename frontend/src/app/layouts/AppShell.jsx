/**
 * The authenticated application shell: sidebar, header, content, footer.
 *
 * Navigation is built from a declarative list that carries each item's
 * minimum role and feature flag. So an analyst never sees a link to the
 * audit explorer, and turning off `VITE_ENABLE_ABLATION` removes that
 * route from the menu as well as from the router — one list, no drift
 * between what is shown and what is reachable.
 *
 * মেনু একটা তালিকা থেকে তৈরি, যেখানে প্রতিটা আইটেমের role আর feature flag
 * লেখা। তাই মেনুতে যা দেখা যায় আর যা আসলে খোলা যায় — দুটো আলাদা হতে পারে না।
 */
import {
  AuditOutlined,
  BarChartOutlined,
  CommentOutlined,
  DatabaseOutlined,
  ExperimentOutlined,
  GithubOutlined,
  LinkedinOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  MessageOutlined,
  MoonOutlined,
  SettingOutlined,
  SunOutlined,
  TagsOutlined,
  ThunderboltOutlined,
} from "@ant-design/icons";
import {
  Avatar,
  Button,
  Dropdown,
  Layout,
  Menu,
  Tag,
  Tooltip,
  Typography,
} from "antd";
import { Suspense, useMemo, useState } from "react";
import { Outlet, useLocation, useNavigate } from "react-router-dom";

import { useFocusableScrollRegions } from "@/hooks/useFocusableScrollRegions";
import { useAuth } from "@/app/providers/AuthProvider";
import { useTheme } from "@/app/providers/ThemeProvider";
import ErrorBoundary from "@/components/ErrorBoundary/ErrorBoundary";
import { roleAtLeast } from "@/utils/roles";
import { PATHS } from "@/config/application-paths";
import { env } from "@/shared/config/environment";

const { Header, Sider, Content, Footer } = Layout;
const { Text } = Typography;

/**
 * Navigation, with each item's access requirement attached.
 *
 * @type {Array<{key: string, path: string, label: string, icon: React.ReactNode, minimumRole: string, enabled: boolean}>}
 */
const NAV_ITEMS = [
  {
    key: "dashboard",
    path: PATHS.dashboard,
    label: "Overview",
    icon: <BarChartOutlined />,
    minimumRole: "viewer",
    enabled: true,
  },
  {
    key: "ask",
    path: PATHS.ask,
    label: "Ask",
    icon: <MessageOutlined />,
    minimumRole: "viewer",
    enabled: true,
  },
  {
    key: "retrieval-lab",
    path: PATHS.retrievalLab,
    label: "Retrieval Lab",
    icon: <ThunderboltOutlined />,
    minimumRole: "viewer",
    enabled: env.features.retrievalLab,
  },
  {
    key: "corpus",
    path: PATHS.corpus,
    label: "Corpus",
    icon: <DatabaseOutlined />,
    minimumRole: "viewer",
    enabled: env.features.corpusManager,
  },
  {
    key: "golden-set",
    path: PATHS.goldenSet,
    label: "Golden Set",
    icon: <TagsOutlined />,
    minimumRole: "viewer",
    enabled: env.features.goldenEditor,
  },
  {
    key: "feedback",
    path: PATHS.feedback,
    label: "Answer Feedback",
    icon: <CommentOutlined />,
    // Reviewer, not viewer: the queue is a list of the questions the
    // system gets wrong, and promoting from it changes the dataset every
    // published number rests on.
    minimumRole: "reviewer",
    enabled: env.features.feedbackQueue,
  },
  {
    key: "evaluation",
    path: PATHS.evaluation,
    label: "Evaluation",
    icon: <ExperimentOutlined />,
    minimumRole: "viewer",
    enabled: env.features.evaluation,
  },
  {
    key: "ablation",
    path: PATHS.ablation,
    label: "Ablation",
    icon: <BarChartOutlined />,
    minimumRole: "viewer",
    enabled: env.features.ablation,
  },
  {
    key: "audit",
    path: PATHS.audit,
    label: "Audit Trail",
    icon: <AuditOutlined />,
    minimumRole: "admin",
    enabled: env.features.auditExplorer,
  },
  {
    key: "settings",
    path: PATHS.settings,
    label: "Configuration",
    icon: <SettingOutlined />,
    minimumRole: "viewer",
    enabled: true,
  },
];

export function AppShell() {
  const [collapsed, setCollapsed] = useState(false);
  // Keyboard access to wide tables, which antd does not provide.
  useFocusableScrollRegions();
  const { user, logout } = useAuth();
  const { isDark, setMode, mode } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();

  const visibleItems = useMemo(
    () =>
      NAV_ITEMS.filter(
        (item) =>
          item.enabled && roleAtLeast(user?.role ?? "", item.minimumRole)
      ),
    [user?.role]
  );

  // Longest-prefix match, so /evaluation/runs/abc highlights Evaluation
  // rather than nothing.
  const selectedKey = useMemo(() => {
    const matches = visibleItems
      .filter(
        (item) =>
          location.pathname === item.path ||
          (item.path !== "/" && location.pathname.startsWith(item.path))
      )
      .sort((a, b) => b.path.length - a.path.length);
    return matches[0]?.key ?? "dashboard";
  }, [location.pathname, visibleItems]);

  return (
    <Layout className="min-h-screen">
      <Sider
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        trigger={null}
        width={236}
        breakpoint="lg"
        collapsedWidth={64}
        className="border-r border-line"
      >
        <div className="flex h-16 items-center gap-3 px-4">
          <div
            className="flex size-9 shrink-0 items-center justify-center rounded-brand font-bold text-white"
            style={{ backgroundColor: env.brand.primary }}
            aria-hidden="true"
          >
            {env.brand.logoGlyph}
          </div>
          {!collapsed ? (
            <div className="min-w-0">
              <div className="truncate font-semibold leading-tight">
                {env.brand.appName}
              </div>
              <div className="truncate text-xs text-slate">
                {env.brand.orgShortName}
              </div>
            </div>
          ) : null}
        </div>

        <Menu
          mode="inline"
          selectedKeys={[selectedKey]}
          items={visibleItems.map((item) => ({
            key: item.key,
            icon: item.icon,
            label: item.label,
          }))}
          onClick={({ key }) => {
            const target = visibleItems.find((item) => item.key === key);
            if (target) navigate(target.path);
          }}
          className="border-e-0"
        />
      </Sider>

      <Layout>
        <Header className="flex h-16 items-center justify-between gap-4 border-b border-line px-4">
          <div className="flex min-w-0 items-center gap-3">
            <Button
              type="text"
              icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              onClick={() => setCollapsed((previous) => !previous)}
              aria-label={
                collapsed ? "Expand navigation" : "Collapse navigation"
              }
            />
            <Text className="hidden truncate text-slate sm:inline">
              {env.brand.tagline}
            </Text>
          </div>

          <div className="flex shrink-0 items-center gap-2">
            <Tooltip
              title={`Theme: ${mode}. Click to switch to ${isDark ? "light" : "dark"}.`}
            >
              <Button
                type="text"
                icon={isDark ? <SunOutlined /> : <MoonOutlined />}
                onClick={() => setMode(isDark ? "light" : "dark")}
                aria-label="Toggle colour theme"
              />
            </Tooltip>

            <Dropdown
              menu={{
                items: [
                  {
                    key: "role",
                    label: (
                      <div className="py-1">
                        <div className="font-medium">{user?.full_name}</div>
                        <div className="text-xs text-slate">{user?.email}</div>
                      </div>
                    ),
                    disabled: true,
                  },
                  { type: "divider" },
                  {
                    key: "logout",
                    icon: <LogoutOutlined />,
                    label: "Sign out",
                    onClick: () => void logout(),
                  },
                ],
              }}
              placement="bottomRight"
            >
              <button
                type="button"
                className="flex items-center gap-2 rounded-brand px-2 py-1 transition-colors hover:bg-soft focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
                aria-label="Account menu"
              >
                <Avatar
                  size="small"
                  style={{ backgroundColor: env.brand.accent }}
                >
                  {(user?.full_name ?? "?").charAt(0).toUpperCase()}
                </Avatar>
                <Tag className="m-0 hidden capitalize sm:inline">
                  {user?.role}
                </Tag>
              </button>
            </Dropdown>
          </div>
        </Header>

        <Content className="p-4 sm:p-6">
          {/* A boundary per route, keyed by pathname: a crash on one
              screen does not take down the shell, and navigating away
              resets it rather than leaving the error latched. */}
          <ErrorBoundary key={location.pathname}>
            <Suspense fallback={<RouteFallback />}>
              <Outlet />
            </Suspense>
          </ErrorBoundary>
        </Content>

        <Footer className="border-t border-line py-4 text-center text-xs text-slate">
          <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1">
            <span>
              {env.brand.appLongName} · {env.brand.orgName}
            </span>
            <span className="hidden sm:inline">·</span>
            <span>
              Built by{" "}
              <a
                href={env.author.githubUrl}
                target="_blank"
                rel="noreferrer noopener"
                className="text-brand hover:underline"
              >
                {env.author.name}
              </a>
            </span>
            <span className="inline-flex items-center gap-3">
              <a
                href={env.author.githubUrl}
                target="_blank"
                rel="noreferrer noopener"
                aria-label="GitHub profile"
                className="hover:text-brand"
              >
                <GithubOutlined />
              </a>
              <a
                href={env.author.linkedinUrl}
                target="_blank"
                rel="noreferrer noopener"
                aria-label="LinkedIn profile"
                className="hover:text-brand"
              >
                <LinkedinOutlined />
              </a>
              <a
                href={env.author.repoUrl}
                target="_blank"
                rel="noreferrer noopener"
                className="hover:text-brand"
              >
                Source
              </a>
            </span>
          </div>
        </Footer>
      </Layout>
    </Layout>
  );
}

/** Placeholder while a lazily-loaded route is fetched. */
function RouteFallback() {
  return (
    <div className="space-y-4">
      <div className="h-8 w-64 animate-pulse rounded-brand bg-soft" />
      <div className="h-32 animate-pulse rounded-brand bg-soft" />
      <div className="h-64 animate-pulse rounded-brand bg-soft" />
    </div>
  );
}

export default AppShell;
