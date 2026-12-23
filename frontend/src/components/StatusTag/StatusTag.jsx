/**
 * A status tag whose contrast is a measured property, not a hope.
 *
 * Ant Design's preset tag colours (`<Tag color="green">`) put green-7
 * text on a green-1 background, which measures **3.37:1** — below WCAG AA
 * for the 12px text a tag renders. Reseeding the preset palette does not
 * rescue it either: every palette antd derives tops out near 4.4:1, and
 * the seeds that come closest produce a muddy background. So the pairs
 * are stated outright, as CSS custom properties in `index.css`, each one
 * measured at 8:1 or better in both themes — and every status tag in the
 * application comes from this one component.
 *
 * The theme switch is handled by `[data-theme="dark"]` in CSS rather than
 * by a React hook, so this component works in any test or screen that
 * renders it without the theme provider.
 *
 * antd-এর preset tag রঙের contrast 3.37:1 — AA পাশ করে না, seed বদলেও
 * 4.4:1-এর বেশি ওঠে না। তাই রং CSS variable-এ সরাসরি লেখা, প্রতিটি জোড়া
 * মাপা, আর theme বদল CSS-ই সামলায়।
 */
import { Tag } from "antd";

/** The tones this application has. A new one needs a measured pair. */
const TONES = ["success", "warning", "danger", "neutral"];

/**
 * @param {Object} props
 * @param {"success"|"warning"|"danger"|"neutral"} [props.tone]
 * @param {string} [props.className]
 * @param {React.ReactNode} [props.icon]
 * @param {React.ReactNode} props.children
 */
export function StatusTag({ tone = "neutral", className, icon, children }) {
  const name = TONES.includes(tone) ? tone : "neutral";

  return (
    <Tag
      className={className}
      icon={icon}
      style={{
        backgroundColor: `var(--tag-${name}-bg)`,
        color: `var(--tag-${name}-fg)`,
        borderColor: `var(--tag-${name}-border)`,
      }}
    >
      {children}
    </Tag>
  );
}
