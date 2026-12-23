/**
 * A click-to-copy identifier.
 *
 * Exists because of one concrete workflow: writing a golden label means
 * putting an exact `chunk_id` into a JSONL file, and transcribing
 * `1dfd4f8bf404:s0019` by hand is both tedious and a reliable source of
 * typos that later present as unexplained recall loss.
 *
 * golden label লেখার সময় chunk_id হাতে টাইপ করতে হয় — একটা অক্ষর ভুল
 * হলে label আর মেলে না, আর সেটা পরে recall কমে যাওয়া হিসেবে দেখা যায়।
 */
import { CheckOutlined, CopyOutlined } from "@ant-design/icons";
import { Tooltip, message } from "antd";
import { useState } from "react";

/**
 * @param {Object} props
 * @param {string} props.value
 * @param {string} [props.label]
 * @param {string} [props.tooltip]
 */
export function CopyText({ value, label, tooltip = "Copy to clipboard" }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      // Reverts so the control can be used again without a remount.
      window.setTimeout(() => setCopied(false), 1600);
    } catch (error) {
      // The Clipboard API requires a secure context, so this genuinely
      // fails over plain HTTP. Telling the user is better than a button
      // that appears to do nothing.
      message.warning(
        "Could not copy — the clipboard needs HTTPS or localhost."
      );
      console.warn("Clipboard write failed:", error);
    }
  };

  return (
    <Tooltip title={copied ? "Copied" : tooltip}>
      <button
        type="button"
        onClick={handleCopy}
        className="inline-flex items-center gap-1 rounded px-1 font-mono text-xs text-slate transition-colors hover:text-brand focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        aria-label={`Copy ${label ?? value}`}
      >
        <span>{label ?? value}</span>
        {copied ? <CheckOutlined /> : <CopyOutlined />}
      </button>
    </Tooltip>
  );
}

export default CopyText;
