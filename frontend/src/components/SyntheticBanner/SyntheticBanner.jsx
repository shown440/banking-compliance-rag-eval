/**
 * States that the shipped corpus is fabricated.
 *
 * Not decoration and not optional. The documents in `data/corpus/` imitate
 * the structure of published regulation but every threshold, deadline and
 * penalty in them is invented. Presenting an answer drawn from them as
 * real regulatory guidance would be the single most damaging thing this
 * project could do, so the statement is rendered on every screen that can
 * show an answer, driven by configuration rather than by anyone
 * remembering.
 *
 * এই banner আলংকারিক নয়। corpus-টা বানানো — এখান থেকে পাওয়া উত্তরকে আসল
 * নিয়ম বলে দেখানো হলে সেটাই এই প্রজেক্টের সবচেয়ে বড় ক্ষতি হবে।
 */
import { ExperimentOutlined } from "@ant-design/icons";
import { Alert } from "antd";

import { env } from "@/shared/config/environment";

/**
 * @param {Object} props
 * @param {boolean} [props.allSynthetic]  From GET /corpus/stats
 * @param {boolean} [props.compact]
 */
export function SyntheticBanner({ allSynthetic = true, compact = false }) {
  if (!env.features.showSyntheticBanner) return null;

  return (
    <Alert
      type="warning"
      showIcon
      icon={<ExperimentOutlined />}
      banner={compact}
      className={compact ? "" : "rounded-brand"}
      message={
        allSynthetic
          ? "Synthetic corpus — fabricated for demonstration"
          : "Corpus contains synthetic documents"
      }
      description={
        compact ? undefined : (
          <span>
            The indexed documents imitate the structure of published regulation,
            but every threshold, deadline, penalty and section number in them is
            invented. Answers here demonstrate the retrieval and evaluation
            machinery — they are <strong>not regulatory guidance</strong> and
            must never be cited as such.
          </span>
        )
      }
    />
  );
}

export default SyntheticBanner;
