/**
 * Make horizontally scrolling table viewports reachable by keyboard.
 *
 * Ant Design renders a table's scroll container as a plain `div`. A
 * keyboard-only reader therefore cannot scroll a wide table at all —
 * axe reports it as `scrollable-region-focusable`, and the Evaluation
 * screen's comparison table is exactly that case.
 *
 * The fix has to touch the DOM because the container is antd's, not
 * ours, and the project's rule is that `.ant-*` is never restyled. A
 * `tabindex` is not styling: it adds the stop that the markup is missing
 * and changes nothing visual.
 *
 * antd-এর table scroll container-এ tabindex থাকে না, তাই keyboard দিয়ে চওড়া
 * table স্ক্রল করা যায় না। এখানে শুধু tabindex বসানো হয় — চেহারার কিছু
 * বদলায় না।
 */
import { useEffect } from "react";

/** Containers antd scrolls but does not make focusable. */
const SELECTOR = ".ant-table-content, .ant-table-body";

/**
 * @param {unknown} [dependency] Re-scan when the rendered rows change.
 */
export function useFocusableScrollRegions(dependency) {
  useEffect(() => {
    /** Give every overflowing viewport a tab stop; skip the rest. */
    const scan = () => {
      for (const node of document.querySelectorAll(SELECTOR)) {
        const overflows =
          node.scrollWidth > node.clientWidth ||
          node.scrollHeight > node.clientHeight;
        if (overflows && !node.hasAttribute("tabindex")) {
          node.setAttribute("tabindex", "0");
          // Named, or a screen reader announces an unlabelled group.
          node.setAttribute("role", "region");
          node.setAttribute("aria-label", "Scrollable table");
        }
      }
    };

    scan();
    // Tables arrive asynchronously, and a column can start overflowing on
    // resize alone, so one pass at mount is not enough.
    const observer = new MutationObserver(scan);
    observer.observe(document.body, { childList: true, subtree: true });
    window.addEventListener("resize", scan);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", scan);
    };
  }, [dependency]);
}
