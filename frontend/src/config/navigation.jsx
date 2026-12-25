/**
 * The navigation, and with it the role each screen needs.
 *
 * This lives outside the shell because two places read it: the sidebar
 * renders it, and the router takes each screen's minimum role from it.
 * When those two disagreed, hiding a menu item was the whole of the
 * protection, and typing the path reached a screen that could only show
 * a blank panel and a 403 in the console.
 *
 * এটা shell-এর বাইরে, কারণ দু জায়গা এটা পড়ে: sidebar এটা দেখায়, আর
 * router প্রতিটা স্ক্রিনের ন্যূনতম role এখান থেকেই নেয়। দুটো আলাদা
 * হলে মেনু লুকানোই ছিল পুরো সুরক্ষা।
 */
import {
  AuditOutlined,
  BarChartOutlined,
  CommentOutlined,
  DatabaseOutlined,
  ExperimentOutlined,
  MessageOutlined,
  SettingOutlined,
  TagsOutlined,
  ThunderboltOutlined,
} from "@ant-design/icons";

import { PATHS } from "@/config/application-paths";
import { env } from "@/shared/config/environment";

/**
 * Navigation, with each item's access requirement attached.
 *
 * @type {Array<{key: string, path: string, label: string, icon: React.ReactNode, minimumRole: string, enabled: boolean}>}
 */
export const NAV_ITEMS = [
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
