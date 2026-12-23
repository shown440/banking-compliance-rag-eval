/**
 * Ranked horizontal bars: one metric across question categories.
 *
 * Form: a single series whose job is magnitude, low to high — so ranked
 * horizontal bars and a SEQUENTIAL colour job, not categorical. One
 * series needs no legend box; the title names it.
 *
 * Depth encodes the same quantity as length, drawn from the monotonic
 * lightness steps of one hue. A rainbow here would imply the categories
 * have identities that matter, and they do not — the ranking is the point.
 *
 * Why this chart earns its place: the aggregate says the system is weak,
 * this says WHERE. "Retrieval is fine except on `penalty` questions" is
 * actionable; "Recall@5 is 0.84" is not.
 *
 * এটা একক series, কাজ হলো মান তুলনা — তাই এক রঙের গাঢ়ত্ব, rainbow নয়।
 * মোট সংখ্যা বলে সিস্টেম দুর্বল; এই চার্ট বলে কোথায় দুর্বল।
 */
import {
  Bar,
  BarChart,
  Cell,
  CartesianGrid,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useTheme } from "@/app/providers/ThemeProvider";
import {
  AXIS,
  MARK,
  SEQUENTIAL_STEPS,
  tooltipStyle,
} from "@/shared/charts/chart-tokens";

/**
 * Pick a sequential step for a 0–1 value.
 *
 * @param {number} value
 * @returns {string}
 */
function stepFor(value) {
  const index = Math.min(
    Math.max(Math.floor(value * SEQUENTIAL_STEPS.length), 0),
    SEQUENTIAL_STEPS.length - 1
  );
  return SEQUENTIAL_STEPS[index];
}

/**
 * @param {Object} props
 * @param {Array<{category: string, value: number, count: number}>} props.rows
 * @param {string} [props.valueLabel]
 */
export function CategoryPerformanceChart({ rows, valueLabel = "Recall@5" }) {
  const { isDark } = useTheme();
  const axis = isDark ? AXIS.dark : AXIS.light;
  const tooltip = tooltipStyle(isDark);

  // Largest first: a ranked bar chart is read top to bottom.
  const ordered = [...rows].sort((a, b) => b.value - a.value);
  const height = Math.max(ordered.length * 34 + 40, 200);

  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart
        data={ordered}
        layout="vertical"
        margin={{ top: 4, right: 52, bottom: 4, left: 8 }}
        barCategoryGap="22%"
      >
        <CartesianGrid
          horizontal={false}
          stroke={axis.grid}
          strokeDasharray="2 4"
        />
        <XAxis
          type="number"
          domain={[0, 1]}
          ticks={[0, 0.5, 1]}
          tick={{ fill: axis.text, fontSize: 11 }}
          axisLine={{ stroke: axis.line }}
          tickLine={false}
        />
        <YAxis
          type="category"
          dataKey="category"
          width={120}
          tick={{ fill: axis.text, fontSize: 11 }}
          axisLine={false}
          tickLine={false}
          interval={0}
        />
        <Tooltip
          {...tooltip}
          cursor={{ fill: isDark ? "#1F2937" : "#F1F5F9" }}
          formatter={(value, _name, item) => [
            `${Number(value).toFixed(3)} over ${item?.payload?.count ?? 0} question(s)`,
            valueLabel,
          ]}
        />
        <Bar
          dataKey="value"
          name={valueLabel}
          radius={[0, MARK.barRadius, MARK.barRadius, 0]}
          maxBarSize={MARK.barMaxSize}
          isAnimationActive={false}
        >
          {ordered.map((row) => (
            <Cell key={row.category} fill={stepFor(row.value)} />
          ))}
          <LabelList
            dataKey="value"
            position="right"
            formatter={(value) => Number(value).toFixed(3)}
            style={{ fill: axis.text, fontSize: 10 }}
          />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export default CategoryPerformanceChart;
