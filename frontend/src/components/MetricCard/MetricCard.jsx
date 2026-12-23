/**
 * A single measured metric, with its interval and its meaning.
 *
 * Every element here is deliberate:
 *
 *   • the **value**, coloured by quality band so "0.62" is legible;
 *   • the **confidence interval**, because a point estimate on 32
 *     questions is not a result — "0.71 vs 0.68" is indistinguishable
 *     from noise until you know the intervals;
 *   • the **meaning**, in one sentence, because a wall of eight numbers
 *     with no explanation is a quiz rather than a report.
 *
 * প্রতিটা সংখ্যার সাথে interval আর অর্থ — দুটোই দেখানো হয়। একটা সংখ্যা
 * একা কিছু প্রমাণ করে না, আর ব্যাখ্যা ছাড়া সংখ্যা পড়া যায় না।
 */
import { InfoCircleOutlined } from "@ant-design/icons";
import { Card, Tooltip, Typography } from "antd";

import { formatInterval, formatMetric, metricColour } from "@/utils/metrics";

const { Text } = Typography;

/**
 * @param {Object} props
 * @param {string} props.label
 * @param {number | null | undefined} props.value
 * @param {{ mean: number, lower: number, upper: number } | null} [props.interval]
 * @param {string} [props.meaning]
 * @param {boolean} [props.inverted]  True when a LOWER value is better
 * @param {string} [props.suffix]
 * @param {React.ReactNode} [props.extra]
 */
export function MetricCard({
  label,
  value,
  interval = null,
  meaning = "",
  inverted = false,
  suffix = "",
  extra = null,
}) {
  const colour = metricColour(value, { inverted });

  return (
    <Card
      size="small"
      className="h-full shadow-soft"
      styles={{ body: { padding: 16 } }}
    >
      <div className="flex items-start justify-between gap-2">
        <Text className="text-xs font-medium uppercase tracking-wide text-slate">
          {label}
        </Text>
        {meaning ? (
          <Tooltip title={meaning}>
            <InfoCircleOutlined
              className="mt-0.5 text-slate"
              aria-label={`What ${label} means`}
            />
          </Tooltip>
        ) : null}
      </div>

      <div className="mt-2 flex items-baseline gap-1">
        <span
          className="font-mono text-3xl font-semibold leading-none"
          style={{ color: colour }}
        >
          {formatMetric(value)}
        </span>
        {suffix ? <span className="text-sm text-slate">{suffix}</span> : null}
      </div>

      {interval ? (
        <Tooltip title="95% bootstrap confidence interval. If two configurations' intervals overlap, the difference between them may be noise.">
          <div className="mt-1 font-mono text-xs text-slate">
            95% CI {formatInterval(interval)}
          </div>
        </Tooltip>
      ) : null}

      {extra ? <div className="mt-2">{extra}</div> : null}
    </Card>
  );
}

export default MetricCard;
