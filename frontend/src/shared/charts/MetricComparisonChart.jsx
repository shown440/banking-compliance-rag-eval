/**
 * Grouped horizontal bars comparing configurations on three metrics.
 *
 * Form: the job is "tell distinct series apart across categories", which
 * is the grouped-bar case. Horizontal because configuration names are
 * long — rotated labels on a vertical chart are a known anti-pattern.
 *
 * Colour: three categorical hues in fixed order from the validated
 * palette. One axis only, 0–1, shared by all three metrics because they
 * are all 0–1 scores — so no dual axis, ever.
 *
 * Accessibility: a legend is always present for three series, each bar
 * carries a direct label, a hover tooltip is standard, and the table
 * beneath the chart is the non-visual equivalent. Identity is therefore
 * never carried by colour alone.
 *
 * তিনটা metric-ই 0–1 scale-এ, তাই একটাই axis — দুটো y-axis কখনো নয়।
 * রং ছাড়াও পরিচয় বোঝা যায়: legend, সরাসরি লেবেল আর নিচের টেবিল।
 */
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { useTheme } from "@/app/providers/ThemeProvider";
import {
  AXIS,
  CATEGORICAL,
  MARK,
  MUTED,
  tooltipStyle,
} from "@/shared/charts/chart-tokens";

/** The three metrics shown, in a fixed order so hues never move. */
const SERIES = [
  { key: "recall_at_5", label: "Recall@5", colour: CATEGORICAL[0] },
  { key: "mrr", label: "MRR", colour: CATEGORICAL[1] },
  { key: "ndcg_at_5", label: "nDCG@5", colour: CATEGORICAL[2] },
];

/**
 * @param {Object} props
 * @param {Array<{name: string, recall_at_5: number, mrr: number, ndcg_at_5: number, isBaseline?: boolean, documentLevel?: boolean}>} props.rows
 * @param {number} [props.height]
 */
export function MetricComparisonChart({ rows, height }) {
  const { isDark } = useTheme();
  const axis = isDark ? AXIS.dark : AXIS.light;
  const tooltip = tooltipStyle(isDark);

  // Height grows with the row count so bars never compress to slivers.
  const computedHeight = height ?? Math.max(rows.length * 68 + 60, 260);

  return (
    <ResponsiveContainer width="100%" height={computedHeight}>
      <BarChart
        data={rows}
        layout="vertical"
        margin={{ top: 8, right: 56, bottom: 8, left: 8 }}
        barGap={MARK.barGap}
        barCategoryGap={MARK.barCategoryGap}
      >
        {/* Recessive grid: vertical lines only, since the value axis is x. */}
        <CartesianGrid
          horizontal={false}
          stroke={axis.grid}
          strokeDasharray="2 4"
        />
        <XAxis
          type="number"
          domain={[0, 1]}
          ticks={[0, 0.25, 0.5, 0.75, 1]}
          tick={{ fill: axis.text, fontSize: 11 }}
          axisLine={{ stroke: axis.line }}
          tickLine={false}
        />
        <YAxis
          type="category"
          dataKey="name"
          width={232}
          tick={{ fill: axis.text, fontSize: 11 }}
          axisLine={false}
          tickLine={false}
          interval={0}
        />
        <Tooltip
          {...tooltip}
          formatter={(value, name) => [Number(value).toFixed(3), name]}
          cursor={{ fill: isDark ? "#1F2937" : "#F1F5F9" }}
        />
        <Legend
          verticalAlign="top"
          align="left"
          height={32}
          iconType="square"
          iconSize={10}
          wrapperStyle={{ fontSize: 12, color: axis.text }}
        />

        {SERIES.map((series) => (
          <Bar
            key={series.key}
            dataKey={series.key}
            name={series.label}
            fill={series.colour}
            // 4px rounded end, anchored to the baseline at x=0.
            radius={[0, MARK.barRadius, MARK.barRadius, 0]}
            maxBarSize={MARK.barMaxSize}
            isAnimationActive={false}
          >
            {rows.map((row) => (
              <Cell
                key={`${series.key}-${row.name}`}
                // A document-level row is greyed: it answers an easier
                // question than the chunk-level rows and is not directly
                // comparable with them. Greying says so without a footnote.
                fill={row.documentLevel ? MUTED : series.colour}
              />
            ))}
            {/* Direct labels on every bar: with three series the legend
                alone would force a colour-match, and the worst adjacent
                pair is only comfortably separated for most, not all,
                colour vision. */}
            <LabelList
              dataKey={series.key}
              position="right"
              formatter={(value) => Number(value).toFixed(3)}
              style={{ fill: axis.text, fontSize: 10 }}
            />
          </Bar>
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

export default MetricComparisonChart;
