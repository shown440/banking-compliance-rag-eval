/**
 * Hides UI that the signed-in user's role does not permit.
 *
 * **This is UX, not security.** The backend enforces authorisation on
 * every request, and it must — anything decided in the browser can be
 * changed in the browser. The purpose here is to avoid showing someone a
 * button that will only ever return 403.
 *
 * এটা নিরাপত্তা নয়, শুধু ব্যবহারের সুবিধা। আসল অনুমোদন backend-এ হয় —
 * ব্রাউজারে নেওয়া সিদ্ধান্ত ব্রাউজারেই বদলে ফেলা যায়।
 */
import { Result } from "antd";

import { useAuth } from "@/app/providers/AuthProvider";
import { roleAtLeast } from "@/utils/roles";

/**
 * @param {Object} props
 * @param {string} props.minimumRole  viewer | analyst | reviewer | admin
 * @param {React.ReactNode} props.children
 * @param {React.ReactNode} [props.fallback] Rendered instead when denied
 * @param {boolean} [props.showMessage] Render an explanation rather than nothing
 */
export function RoleGuard({
  minimumRole,
  children,
  fallback = null,
  showMessage = false,
}) {
  const { user } = useAuth();
  const permitted = Boolean(user) && roleAtLeast(user.role, minimumRole);

  if (permitted) return children;
  if (fallback) return fallback;
  if (!showMessage) return null;

  return (
    <Result
      status="403"
      title="Not available for your role"
      subTitle={`This needs the "${minimumRole}" role or higher. You have "${user?.role ?? "none"}".`}
    />
  );
}

export default RoleGuard;
