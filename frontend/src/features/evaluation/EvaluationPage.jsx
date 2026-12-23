/**
 * Run the golden set and read the results.
 *
 * The screen is arranged around one distinction that the rest of the
 * project rests on: **retrieval-only evaluation is free, full evaluation
 * costs inference.** Retrieval quality is the ceiling on answer quality —
 * a passage never retrieved cannot be cited — so the free measurement is
 * also the more informative one to run while tuning.
 *
 * Every metric is shown with its 95% bootstrap interval, because a point
 * estimate on ~42 questions is not a result. "0.71 against 0.68" is
 * indistinguishable from noise until the intervals are known, and most
 * RAG write-ups never check.
 *
 * retrieval-only eval বিনামূল্যে, full eval-এ inference খরচ হয়। আর
 * retrieval-ই উত্তরের গুণমানের সর্বোচ্চ সীমা — তাই টিউনিং করার সময়
 * বিনামূল্যের মাপটাই বেশি কাজের।
 */
import {
  DollarOutlined,
  ExperimentOutlined,
  ThunderboltOutlined,
  WarningOutlined,
} from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Col,
  Divider,
  Row,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
  message,
} from "antd";
import { useMemo } from "react";
import { Link } from "react-router-dom";

import { StatusTag } from "@/components/StatusTag/StatusTag";
import MetricCard from "@/components/MetricCard/MetricCard";
import PageHeader from "@/components/PageHeader/PageHeader";
import RoleGuard from "@/components/RoleGuard/RoleGuard";
import { PATHS, evaluationRunPath } from "@/config/application-paths";
import {
  useEvaluationRuns,
  useRunEvaluation,
} from "@/features/evaluation/services/evaluation-services";
import { useHealth } from "@/features/dashboard/services/dashboard-services";
import CategoryPerformanceChart from "@/shared/charts/CategoryPerformanceChart";
import { formatDateTime } from "@/utils/format";
import { formatCost, formatLatency, formatMetric } from "@/utils/metrics";

const { Paragraph, Text } = Typography;

/** What each retrieval metric answers. Shown, not assumed. */
const RETRIEVAL_METRICS = [
  {
    key: "recall_at_1",
    label: "Recall@1",
    meaning:
      "Was a relevant passage ranked first? The strictest retrieval test.",
  },
  {
    key: "recall_at_5",
    label: "Recall@5",
    meaning:
      "Was it within the top 5 — the passages actually handed to the model? This is the number that bounds answer quality.",
  },
  {
    key: "recall_at_10",
    label: "Recall@10",
    meaning:
      "The retrieval CEILING. A passage outside the top 10 cannot be rescued by any amount of reranking, so fix this before tuning anything downstream.",
  },
  {
    key: "mrr",
    label: "MRR",
    meaning:
      "Mean reciprocal rank of the first relevant passage. Sensitive to the top of the list in a way recall is not: moving the right passage from rank 5 to rank 1 does not change Recall@5 at all, but it changes the answer.",
  },
  {
    key: "ndcg_at_5",
    label: "nDCG@5",
    meaning:
      "Ranking quality against the ideal ordering. Rewards putting the best passage first, which matters because models weight earlier context more heavily.",
  },
  {
    key: "precision_at_5",
    label: "Precision@5",
    meaning:
      "Share of the model's context window that is relevant. Low is expected and acceptable here: a question usually has one or two relevant passages out of five supplied, so the ceiling is around 0.2–0.4.",
  },
];

/** What each answer metric answers, and how much to trust it. */
const ANSWER_METRICS = [
  {
    key: "faithfulness",
    label: "Faithfulness",
    meaning:
      "Share of the answer's claims the context supports, judged by a separate model. ESTIMATED — a judge shares blind spots with the generator, so treat it as a relative signal between configurations, not an absolute truth.",
  },
  {
    key: "citation_accuracy",
    label: "Citation accuracy",
    meaning:
      "Share of cited passages that are in the golden relevant set. EXACT — set membership, no model involved. This is the answer metric to trust.",
  },
  {
    key: "answer_coverage",
    label: "Coverage",
    meaning:
      "Share of expected key points present. Deterministic substring matching: free and reproducible, but paraphrase-blind.",
  },
  {
    key: "correct_abstention_rate",
    label: "Correct abstention",
    meaning:
      "Share of unanswerable questions the system correctly declined. The benefit of caution.",
  },
  {
    key: "over_abstention_rate",
    label: "Over-abstention",
    meaning:
      "Share of ANSWERABLE questions wrongly declined. The cost of caution. Reported alongside correct abstention, because a system that declines everything would otherwise score a perfect 1.00.",
    inverted: true,
  },
  {
    key: "unsupported_amount_rate",
    label: "Hallucinated figures",
    meaning:
      "Share of answers containing a monetary figure absent from their retrieved context. Should be exactly zero — a fabricated threshold is the most damaging error this system can make.",
    inverted: true,
  },
];

export function EvaluationPage() {
  const runMutation = useRunEvaluation();
  const runsQuery = useEvaluationRuns({ page: 1, pageSize: 10 });
  const { data: health } = useHealth();

  const result = runMutation.data?.result;
  // Memoised so the identity is stable: a fresh [] fallback on every
  // render would invalidate the useMemo below on every render too.
  const perQuestion = useMemo(
    () => runMutation.data?.per_question ?? [],
    [runMutation.data]
  );

  /** Recall@5 aggregated per question category. */
  const categoryRows = useMemo(() => {
    const buckets = new Map();
    perQuestion
      .filter((item) => item.is_answerable)
      .forEach((item) => {
        const bucket = buckets.get(item.category) ?? { sum: 0, count: 0 };
        bucket.sum += item.recall_at_5;
        bucket.count += 1;
        buckets.set(item.category, bucket);
      });
    return [...buckets.entries()].map(([category, bucket]) => ({
      category,
      value: bucket.count === 0 ? 0 : bucket.sum / bucket.count,
      count: bucket.count,
    }));
  }, [perQuestion]);

  /** @param {"retrieval_only" | "full"} mode */
  const run = (mode) => {
    runMutation.mutate(
      {
        mode,
        config_name: mode === "full" ? "full" : "retrieval",
        persist: true,
      },
      {
        onSuccess: () => message.success("Evaluation complete"),
        onError: (error) =>
          message.error(error?.message ?? "Evaluation failed."),
      }
    );
  };

  const historyColumns = [
    {
      title: "Run",
      dataIndex: "run_id",
      key: "run_id",
      width: 150,
      render: (runId) => (
        <Link to={evaluationRunPath(runId)} className="font-mono text-xs">
          {runId.slice(0, 12)}…
        </Link>
      ),
    },
    {
      title: "Mode",
      dataIndex: "mode",
      key: "mode",
      width: 120,
      render: (mode) => (
        <Tag className="m-0" color={mode === "full" ? "purple" : "default"}>
          {mode === "full" ? "full" : "retrieval only"}
        </Tag>
      ),
    },
    {
      title: "n",
      dataIndex: "n_questions",
      key: "n",
      width: 56,
      align: "right",
    },
    {
      title: "Recall@5",
      dataIndex: "recall_at_5",
      key: "recall_at_5",
      width: 94,
      align: "right",
      render: (value) => (
        <span className="font-mono">{formatMetric(value)}</span>
      ),
    },
    {
      title: "MRR",
      dataIndex: "mrr",
      key: "mrr",
      width: 84,
      align: "right",
      render: (value) => (
        <span className="font-mono">{formatMetric(value)}</span>
      ),
    },
    {
      title: "Faithfulness",
      dataIndex: "faithfulness",
      key: "faithfulness",
      width: 112,
      align: "right",
      render: (value) => (
        <span className="font-mono">{formatMetric(value)}</span>
      ),
    },
    {
      title: "Cost",
      dataIndex: "estimated_usd",
      key: "cost",
      width: 84,
      align: "right",
      render: (value) => (
        <span className="font-mono text-xs">{formatCost(value)}</span>
      ),
    },
    {
      title: (
        <Tooltip title="Hash of the retrieval configuration. Two runs sharing a fingerprint are directly comparable; two that do not are different experiments.">
          <span>Config</span>
        </Tooltip>
      ),
      dataIndex: "config_fingerprint",
      key: "fingerprint",
      width: 130,
      render: (value) => (
        <span className="font-mono text-xs text-slate">{value}</span>
      ),
    },
    {
      title: "When",
      dataIndex: "run_at",
      key: "run_at",
      width: 160,
      render: (value) => (
        <span className="text-xs text-slate">{formatDateTime(value)}</span>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Evaluation"
        description={
          <>
            Runs the hand-labelled golden set and reports what the system
            actually achieves, with a 95% bootstrap interval on every metric. A
            point estimate on this many questions is not a result on its own.
          </>
        }
        actions={
          <RoleGuard minimumRole="analyst">
            <Space size={8} wrap>
              <Tooltip title="No language model is called, so this is free. Retrieval quality is the ceiling on answer quality — run this constantly while tuning.">
                <Button
                  type="primary"
                  icon={<ThunderboltOutlined />}
                  loading={runMutation.isPending}
                  onClick={() => run("retrieval_only")}
                >
                  Run retrieval eval (free)
                </Button>
              </Tooltip>
              <RoleGuard minimumRole="reviewer">
                <Tooltip
                  title={
                    health?.is_zero_cost
                      ? "Generates an answer AND judges it for every question. Minutes of local inference, but no money on a local provider."
                      : "Generates an answer AND judges it for every question. This spends money on a paid provider — the cost guard checks the projection before the first call."
                  }
                >
                  <Button
                    icon={<ExperimentOutlined />}
                    loading={runMutation.isPending}
                    onClick={() => run("full")}
                  >
                    Run full eval
                    {health?.is_zero_cost ? null : <DollarOutlined />}
                  </Button>
                </Tooltip>
              </RoleGuard>
            </Space>
          </RoleGuard>
        }
      />

      {health && !health.judge_is_independent ? (
        <Alert
          type="warning"
          showIcon
          icon={<WarningOutlined />}
          className="mb-4"
          message="The judge and the generator are the same model"
          description="Faithfulness will be optimistic — a model prefers its own phrasing. Set JUDGE_MODEL to a different model family in backend/.env, or disclose this wherever the score is published."
        />
      ) : null}

      {runMutation.isPending ? (
        <Alert
          type="info"
          showIcon
          className="mb-4"
          message="Evaluation running"
          description="Retrieval-only finishes in seconds. A full run generates and judges an answer for every question, which on a local model is several minutes — the request has an extended timeout for exactly this."
        />
      ) : null}

      {runMutation.isError ? (
        <Alert
          type="error"
          showIcon
          className="mb-4"
          message="Evaluation failed"
          description={runMutation.error?.message}
        />
      ) : null}

      {result ? (
        <>
          {result.warnings?.length > 0 ? (
            <Alert
              type="warning"
              showIcon
              className="mb-4"
              message="Caveats attached to these numbers"
              description={
                <ul className="ml-4 list-disc space-y-1 text-sm">
                  {result.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              }
            />
          ) : null}

          <Card className="mb-4 shadow-soft" styles={{ body: { padding: 16 } }}>
            <Space size={24} wrap className="text-sm">
              <span>
                <Text className="text-slate">Questions </Text>
                <Text strong>{result.n_questions}</Text>
                <Text className="text-slate">
                  {" "}
                  ({result.n_answerable} answerable, {result.n_unanswerable}{" "}
                  abstention tests)
                </Text>
              </span>
              <span>
                <Text className="text-slate">Index </Text>
                <Text strong>{result.corpus_chunks} chunks</Text>
              </span>
              <span>
                <Text className="text-slate">Latency </Text>
                <Text strong>{formatLatency(result.mean_latency_ms)}</Text>
                <Text className="text-slate">
                  {" "}
                  mean · {formatLatency(result.p95_latency_ms)} p95
                </Text>
              </span>
              <span>
                <Text className="text-slate">Cost </Text>
                <Text strong>{formatCost(result.cost.estimated_usd)}</Text>
                <Text className="text-slate">
                  {" "}
                  ({result.cost.llm_calls} LLM calls)
                </Text>
              </span>
              <Tag className="m-0 font-mono text-xs">
                {result.config_fingerprint}
              </Tag>
            </Space>
          </Card>

          <Divider orientation="left" plain>
            <Text strong>Retrieval</Text>
          </Divider>
          <Row gutter={[12, 12]} className="mb-5">
            {RETRIEVAL_METRICS.map((metric) => (
              <Col key={metric.key} xs={12} sm={8} lg={4}>
                <MetricCard
                  label={metric.label}
                  value={result.retrieval[metric.key]}
                  interval={result.retrieval.intervals?.[metric.key] ?? null}
                  meaning={metric.meaning}
                />
              </Col>
            ))}
          </Row>

          {result.answers ? (
            <>
              <Divider orientation="left" plain>
                <Text strong>Answer quality</Text>
                <Text className="ml-2 text-xs text-slate">
                  judge: {result.answers.judge || "n/a"}
                  {result.answers.judge_is_independent
                    ? " · independent of the generator"
                    : " · SAME model as the generator"}
                </Text>
              </Divider>
              <Row gutter={[12, 12]} className="mb-5">
                {ANSWER_METRICS.map((metric) => (
                  <Col key={metric.key} xs={12} sm={8} lg={4}>
                    <MetricCard
                      label={metric.label}
                      value={result.answers[metric.key]}
                      interval={result.answers.intervals?.[metric.key] ?? null}
                      meaning={metric.meaning}
                      inverted={metric.inverted}
                    />
                  </Col>
                ))}
              </Row>
            </>
          ) : null}

          {categoryRows.length > 1 ? (
            <Card
              className="mb-4 shadow-soft"
              title="Recall@5 by question category"
              extra={
                <Text className="text-xs text-slate">
                  where the system is weak, not just that it is
                </Text>
              }
            >
              <CategoryPerformanceChart rows={categoryRows} />
              {/* The table view: the non-visual equivalent of the chart
                  above, so identity and value never depend on colour. */}
              <Table
                size="small"
                className="mt-3"
                rowKey="category"
                dataSource={[...categoryRows].sort((a, b) => b.value - a.value)}
                pagination={false}
                columns={[
                  { title: "Category", dataIndex: "category", key: "category" },
                  {
                    title: "Questions",
                    dataIndex: "count",
                    key: "count",
                    width: 100,
                    align: "right",
                  },
                  {
                    title: "Recall@5",
                    dataIndex: "value",
                    key: "value",
                    width: 110,
                    align: "right",
                    render: (value) => (
                      <span className="font-mono">{formatMetric(value)}</span>
                    ),
                  },
                ]}
              />
            </Card>
          ) : null}

          {perQuestion.length > 0 ? (
            <Card
              className="mb-4 shadow-soft"
              title="Per-question diagnosis"
              extra={
                <Text className="text-xs text-slate">
                  an aggregate says the system is weak; this says which
                  questions made it weak, and why
                </Text>
              }
            >
              <Table
                size="small"
                rowKey="qid"
                dataSource={[...perQuestion].sort(
                  (a, b) => a.reciprocal_rank - b.reciprocal_rank
                )}
                pagination={{ pageSize: 15, showSizeChanger: false }}
                scroll={{ x: 980 }}
                columns={[
                  {
                    title: "qid",
                    dataIndex: "qid",
                    key: "qid",
                    width: 68,
                    render: (qid) => (
                      <span className="font-mono text-xs">{qid}</span>
                    ),
                  },
                  {
                    title: "Question",
                    dataIndex: "question",
                    key: "question",
                    ellipsis: true,
                  },
                  {
                    title: "RR",
                    dataIndex: "reciprocal_rank",
                    key: "rr",
                    width: 68,
                    align: "right",
                    render: (value) => (
                      <span className="font-mono text-xs">
                        {value.toFixed(2)}
                      </span>
                    ),
                  },
                  {
                    title: "R@5",
                    dataIndex: "recall_at_5",
                    key: "r5",
                    width: 68,
                    align: "right",
                    render: (value) => (
                      <span className="font-mono text-xs">
                        {value.toFixed(2)}
                      </span>
                    ),
                  },
                  {
                    title: "Rank of first hit",
                    dataIndex: "first_relevant_rank",
                    key: "rank",
                    width: 130,
                    align: "right",
                    render: (rank) =>
                      rank === null ? (
                        <StatusTag className="m-0" tone="danger">
                          never found
                        </StatusTag>
                      ) : (
                        <span className="font-mono text-xs">{rank}</span>
                      ),
                  },
                  {
                    title: "Diagnosis",
                    dataIndex: "diagnosis",
                    key: "diagnosis",
                    width: 320,
                    render: (text) => (
                      <span className="text-xs text-slate">{text}</span>
                    ),
                  },
                ]}
              />
            </Card>
          ) : null}
        </>
      ) : null}

      <Card
        className="shadow-soft"
        title="Run history"
        extra={
          <Text className="text-xs text-slate">
            a regression becomes visible instead of anecdotal
          </Text>
        }
      >
        <Table
          size="small"
          rowKey="run_id"
          loading={runsQuery.isPending}
          dataSource={runsQuery.data?.items ?? []}
          columns={historyColumns}
          pagination={false}
          scroll={{ x: 1060 }}
          locale={{
            emptyText:
              "No runs stored yet. Run an evaluation — results persist, so a change in the numbers later is a real change rather than a memory.",
          }}
        />
        <Paragraph className="!mb-0 mt-3 text-xs text-slate">
          Filter by configuration fingerprint to compare like with like: two
          runs sharing a fingerprint were produced under identical retrieval
          settings, so a difference between them is a real change.{" "}
          <Link to={PATHS.ablation} className="text-brand !underline">
            The ablation study
          </Link>{" "}
          compares different configurations against each other instead.
        </Paragraph>
      </Card>
    </div>
  );
}

export default EvaluationPage;
