/**
 * Role privilege ordering.
 *
 * In its own module rather than beside the `RoleGuard` component, because
 * a file that exports both a component and a helper breaks Fast Refresh:
 * editing the helper forces a full reload instead of a hot update.
 *
 * **This is UX, not security.** The backend enforces authorisation on
 * every request, and it must — anything decided in the browser can be
 * changed in the browser. The purpose here is to avoid showing someone a
 * button that will only ever return 403.
 *
 * এটা নিরাপত্তা নয়, শুধু ব্যবহারের সুবিধা — আসল অনুমোদন backend-এ হয়।
 */

/** Least to most privileged. A higher index implies every lower one. */
export const ROLE_ORDER = Object.freeze([
  "viewer",
  "analyst",
  "reviewer",
  "admin",
]);

/**
 * Is `actual` at least as privileged as `minimum`?
 *
 * Compared by ORDER, not equality, so an admin automatically satisfies an
 * analyst requirement. Enumerating allowed roles at each call site is how
 * a new role ends up locked out of screens it should reach.
 *
 * @param {string} actual
 * @param {string} minimum
 * @returns {boolean}
 */
export function roleAtLeast(actual, minimum) {
  const actualIndex = ROLE_ORDER.indexOf(String(actual));
  const requiredIndex = ROLE_ORDER.indexOf(String(minimum));
  if (actualIndex === -1 || requiredIndex === -1) return false;
  return actualIndex >= requiredIndex;
}
