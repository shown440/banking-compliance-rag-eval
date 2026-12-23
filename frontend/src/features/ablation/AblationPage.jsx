/**
 * The ablation study: which design choices actually earn their place.
 *
 * The screen leads with the **saturation warning** when the harness
 * detects one, because that single fact governs how every number below it
 * should be read. If the baseline already places a relevant passage first
 * on 95% of questions, no configuration has room to demonstrate an
 * advantage, and a table of near-identical numbers means "this test set
 * cannot discriminate" — not "these components are equivalent".
 *
 * Each row's **minimum detectable effect** is shown next to its p-value,
 * which turns "not significant" into something actionable. "Not
 * significant" alone conflates *no effect* with *not enough data*, and
 * those call for opposite responses.
 *
 * saturation-এর সতর্কবার্তা সবার আগে, কারণ ওটাই ঠিক করে দেয় নিচের
 * সংখ্যাগুলো কীভাবে পড়তে হবে। baseline-ই যদি প্রায় নিখুঁত হয়, তাহলে
 * একই রকম সংখ্যার মানে "সব সমান" নয় — "এই প্রশ্নসেট পার্থক্য ধরতে পারছে না"।
 */
import {
  BarChartOutlined,
  InfoCircleOutlined,
  PlayCircleOutlined,
  WarningOutlined,
} from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Empty,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
  message,
} from "antd";
import { useMemo } from "react";

import { StatusTag } from "@/components/StatusTag/StatusTag";
import PageHeader from "@/components/PageHeader/PageHeader";
import RoleGuard from "@/components/RoleGuard/RoleGuard";
import {
  useAblationConfigs,
  useRunAblation,
} from "@/features/ablation/services/ablation-services";
import MetricComparisonChart from "@/shared/charts/MetricComparisonChart";
import { env } from "@/shared/config/environment";
import {
  describeEffectSize,
  formatDelta,
  formatMetric,
  formatPValue,
} from "@/utils/metrics";

const { Paragraph, Text } = Typography;

export function AblationPage() {
  const configsQuery = useAblationConfigs();
  const runMutation = useRunAblation();
  const study = runMutation.data?.study;

  const chartRows = useMemo(
    () =>
      (study?.entries ?? []).map((entry) => ({
        name: entry.config.name,
        recall_at_5: entry.result.retrieval.recall_at_5,
        mrr: entry.result.retrieval.mrr,
        ndcg_at_5: entry.result.retrieval.ndcg_at_5,
        isBaseline: entry.is_baseline,
        documentLevel: entry.document_level_scoring,
      })),
    [study]
  );

  /** Every significance test, flattened for the table. */
  const significanceRows = useMemo(
    () =>
      (study?.entries ?? []).flatMap((entry) =>
        entry.significance.map((test) => ({
          key: `${entry.config.name}-${test.metric}`,
          config: entry.config.name,
          ...test,
        }))
      ),
    [study]
  );

  const saturated = significanceRows.some((row) => row.baseline_is_saturated);

  const run = () => {
    runMutation.mutate(
      { store: "memory", mode: "retrieval_only", persist: true },
      {
        onSuccess: () => message.success("Ablation complete"),
        onError: (error) => message.error(error?.message ?? "Ablation failed."),
      }
    );
  };

  const resultColumns = [
    {
      title: "Configuration",
      key: "config",
      width: 280,
      fixed: "left",
      render: (_value, record) => (
        <div className="min-w-0">
          <Space size={6} wrap>
            <Text strong className="text-sm">
              {record.config.name}
            </Text>
            {record.is_baseline ? (
              <Tag className="m-0 text-xs">baseline</Tag>
            ) : null}
            {record.document_level_scoring ? (
              <Tooltip title="Scored on DOCUMENT ids, because this configuration re-chunks the corpus and chunk-level labels cannot resolve. Both sides are projected, so the question becomes 'did the right document appear in the top k' — a strictly easier question. Comparable with the other document-level rows, NOT with the chunk-level ones.">
                <StatusTag className="m-0 text-xs" tone="warning">
                  document-level
                </StatusTag>
              </Tooltip>
            ) : null}
          </Space>
          <Paragraph className="!mb-0 text-xs text-slate">
            {record.config.rationale}
          </Paragraph>
        </div>
      ),
    },
    {
      title: "R@1",
      key: "r1",
      width: 76,
      align: "right",
      render: (_v, record) => (
        <span className="font-mono text-xs">
          {formatMetric(record.result.retrieval.recall_at_1)}
        </span>
      ),
    },
    {
      title: "R@5",
      key: "r5",
      width: 76,
      align: "right",
      render: (_v, record) => (
        <span className="font-mono text-xs">
          {formatMetric(record.result.retrieval.recall_at_5)}
        </span>
      ),
    },
    {
      title: "MRR",
      key: "mrr",
      width: 76,
      align: "right",
      render: (_v, record) => (
        <span className="font-mono text-xs">
          {formatMetric(record.result.retrieval.mrr)}
        </span>
      ),
    },
    {
      title: "nDCG@5",
      key: "ndcg",
      width: 86,
      align: "right",
      render: (_v, record) => (
        <span className="font-mono text-xs">
          {formatMetric(record.result.retrieval.ndcg_at_5)}
        </span>
      ),
    },
    {
      title: "Δ MRR",
      key: "delta",
      width: 86,
      align: "right",
      render: (_v, record) =>
        record.is_baseline ? (
          <span className="text-xs text-slate">—</span>
        ) : (
          <span className="font-mono text-xs">
            {formatDelta(record.deltas?.mrr)}
          </span>
        ),
    },
    {
      title: (
        <Tooltip title="Mean retrieval latency. Reranking is the dominant cost: it runs a cross-encoder over every candidate.">
          <span>ms</span>
        </Tooltip>
      ),
      key: "latency",
      width: 70,
      align: "right",
      render: (_v, record) => (
        <span className="font-mono text-xs">
          {Math.round(record.result.mean_latency_ms)}
        </span>
      ),
    },
    {
      title: "Chunks",
      key: "chunks",
      width: 80,
      align: "right",
      render: (_v, record) => (
        <span className="font-mono text-xs">{record.chunks_indexed}</span>
      ),
    },
  ];

  const significanceColumns = [
    { title: "Configuration", dataIndex: "config", key: "config", width: 250 },
    { title: "Metric", dataIndex: "metric", key: "metric", width: 110 },
    {
      title: "Baseline",
      dataIndex: "baseline_mean",
      key: "baseline",
      width: 90,
      align: "right",
      render: (value) => (
        <span className="font-mono text-xs">{formatMetric(value)}</span>
      ),
    },
    {
      title: "Variant",
      dataIndex: "variant_mean",
      key: "variant",
      width: 90,
      align: "right",
      render: (value) => (
        <span className="font-mono text-xs">{formatMetric(value)}</span>
      ),
    },
    {
      title: "Δ",
      dataIndex: "delta",
      key: "delta",
      width: 80,
      align: "right",
      render: (value) => (
        <span className="font-mono text-xs">{formatDelta(value)}</span>
      ),
    },
    {
      title: (
        <Tooltip title="Paired permutation test: the share of random re-pairings whose difference was at least as large as the observed one. Below α it is unlikely to be an artefact of which questions happen to be in the set.">
          <span>p</span>
        </Tooltip>
      ),
      dataIndex: "p_value",
      key: "p",
      width: 90,
      align: "right",
      render: (value, record) => (
        <span className="font-mono text-xs">
          {formatPValue(value, record.permutations)}
        </span>
      ),
    },
    {
      title: (
        <Tooltip title="The smallest difference this many questions could reliably detect (α=0.05, power=0.80). Where the observed Δ is SMALLER than this, the experiment was underpowered — which is a different conclusion from 'no effect'.">
          <span>Min. detectable</span>
        </Tooltip>
      ),
      dataIndex: "minimum_detectable_effect",
      key: "mde",
      width: 130,
      align: "right",
      render: (value, record) => {
        const underpowered =
          Number.isFinite(value) && Math.abs(record.delta) < value;
        return (
          <Tooltip
            title={
              underpowered
                ? "The observed difference is smaller than this set can resolve. Underpowered, not absent."
                : undefined
            }
          >
            <span
              className="font-mono text-xs"
              style={{ color: underpowered ? env.status.warning : undefined }}
            >
              {formatDelta(value)}
            </span>
          </Tooltip>
        );
      },
    },
    {
      title: "Verdict",
      key: "verdict",
      width: 150,
      render: (_value, record) => {
        if (record.is_significant) {
          return (
            <Space size={4}>
              <StatusTag className="m-0" tone="success">
                significant
              </StatusTag>
              <Text className="text-xs text-slate">
                {describeEffectSize(record.effect_size)}
              </Text>
            </Space>
          );
        }
        const underpowered =
          Number.isFinite(record.minimum_detectable_effect) &&
          Math.abs(record.delta) < record.minimum_detectable_effect;
        return (
          <Tag color={underpowered ? "orange" : "default"} className="m-0">
            {underpowered ? "underpowered" : "no effect found"}
          </Tag>
        );
      },
    },
  ];

  return (
    <div>
      <PageHeader
        title="Ablation study"
        description={
          <>
            Each configuration isolates one design decision, measured on the
            same golden set and the same corpus, with a paired permutation test
            against the baseline. A difference without a p-value is not a
            finding.
          </>
        }
        actions={
          <RoleGuard minimumRole="admin" showMessage={false}>
            <Button
              type="primary"
              icon={<PlayCircleOutlined />}
              loading={runMutation.isPending}
              onClick={run}
            >
              Run the study
            </Button>
          </RoleGuard>
        }
      />

      {runMutation.isPending ? (
        <Alert
          type="info"
          showIcon
          className="mb-4"
          message="Study running"
          description="One index is built per configuration, in memory. Exact nearest-neighbour search is used deliberately: an approximate index can miss a true neighbour, and a measured difference must not be an artefact of the index rather than the change being tested."
        />
      ) : null}

      {runMutation.isError ? (
        <Alert
          type="error"
          showIcon
          className="mb-4"
          message="Ablation failed"
          description={runMutation.error?.message}
        />
      ) : null}

      {study ? (
        <>
          {saturated ? (
            <Alert
              type="warning"
              showIcon
              icon={<WarningOutlined />}
              className="mb-4"
              message="Read this before the table: the retrieval task on this corpus is saturated"
              description={
                <Paragraph className="!mb-0">
                  The baseline already places a relevant passage first on nearly
                  every question, so no configuration has headroom to
                  demonstrate an advantage. The differences below are noise, and
                  every p-value reflects that honestly rather than dressing
                  noise as a finding. The correct conclusion is{" "}
                  <strong>“not measurable on this corpus”</strong>, not “these
                  components are equivalent”. Resolving them needs a larger,
                  harder corpus — thousands of chunks with near-duplicate
                  distractors — and more labelled questions.
                </Paragraph>
              }
            />
          ) : null}

          <Card
            className="mb-4 shadow-soft"
            title="Measured comparison"
            extra={
              <Space size={8}>
                <Text className="text-xs text-slate">
                  best MRR: {study.best_by_mrr}
                </Text>
                <Tag className="m-0 text-xs">n={study.n_questions}</Tag>
              </Space>
            }
          >
            <MetricComparisonChart rows={chartRows} />
            <Text className="mt-2 block text-xs text-slate">
              Grey bars are scored on document ids rather than chunk ids — an
              easier question, so they read higher and are not directly
              comparable with the coloured rows.
            </Text>
          </Card>

          <Card className="mb-4 shadow-soft" title="Configurations and results">
            <Table
              size="small"
              rowKey={(record) => record.config.name}
              dataSource={study.entries}
              columns={resultColumns}
              pagination={false}
              scroll={{ x: 1100 }}
            />
          </Card>

          {significanceRows.length > 0 ? (
            <Card
              className="mb-4 shadow-soft"
              title="Significance against the baseline"
              extra={
                <Text className="text-xs text-slate">
                  paired permutation test · {significanceRows[0]?.permutations}{" "}
                  permutations · α=
                  {significanceRows[0]?.alpha}
                </Text>
              }
            >
              <Table
                size="small"
                rowKey="key"
                dataSource={significanceRows}
                columns={significanceColumns}
                pagination={false}
                scroll={{ x: 1100 }}
              />
            </Card>
          ) : null}

          <Card
            className="shadow-soft"
            title={
              <Space size={8}>
                <InfoCircleOutlined />
                <span>Findings</span>
              </Space>
            }
            extra={
              <Text className="text-xs text-slate">
                generated from the numbers, never typed by hand
              </Text>
            }
          >
            <ul className="ml-4 list-disc space-y-2 text-sm">
              {study.findings.map((finding) => (
                <li key={finding}>{finding}</li>
              ))}
            </ul>
            <Paragraph className="!mb-0 mt-3 text-xs text-slate">
              These sentences are produced from the measured values by code.
              Hand-written conclusions drift away from the table above them the
              first time the numbers change, and then the prose is confidently
              wrong — which is worse than no prose.
            </Paragraph>
          </Card>
        </>
      ) : (
        <Card className="shadow-soft">
          {configsQuery.data ? (
            <>
              <Paragraph className="text-slate">
                The study compares these configurations. Each isolates one
                decision; the baseline is what almost every RAG tutorial builds.
              </Paragraph>
              <Table
                size="small"
                rowKey="name"
                dataSource={configsQuery.data.configs}
                pagination={false}
                columns={[
                  {
                    title: "Configuration",
                    dataIndex: "name",
                    key: "name",
                    width: 260,
                    render: (name, record) => (
                      <Space size={6}>
                        <Text strong className="text-sm">
                          {name}
                        </Text>
                        {record.is_baseline ? (
                          <Tag className="m-0 text-xs">baseline</Tag>
                        ) : null}
                      </Space>
                    ),
                  },
                  {
                    title: "Why it is in the study",
                    dataIndex: "rationale",
                    key: "rationale",
                    render: (text) => (
                      <span className="text-xs text-slate">{text}</span>
                    ),
                  },
                ]}
              />
              <Alert
                type="info"
                showIcon
                className="mt-4"
                message={configsQuery.data.note}
              />
              <div className="mt-4 text-center">
                <RoleGuard
                  minimumRole="admin"
                  fallback={
                    <Text className="text-slate">
                      Running a study needs the admin role — it is the most
                      expensive operation in the system.
                    </Text>
                  }
                >
                  <Button
                    type="primary"
                    size="large"
                    icon={<BarChartOutlined />}
                    loading={runMutation.isPending}
                    onClick={run}
                  >
                    Run the study
                  </Button>
                </RoleGuard>
              </div>
            </>
          ) : (
            <Empty description="Loading configurations…" />
          )}
        </Card>
      )}
    </div>
  );
}

export default AblationPage;
