/**
 * One stored evaluation run, in full.
 *
 * A stored run is immutable, which is the point: the configuration that
 * produced it travels with it. A metric without its conditions is not a
 * result, and two runs are only comparable if what differed between them
 * is known.
 *
 * একটা সংরক্ষিত run অপরিবর্তনীয় — তার সাথে কোন কনফিগে সেটা হয়েছে সেটাও
 * থাকে। শর্ত ছাড়া কোনো সংখ্যা ফলাফল নয়।
 */
import { ArrowLeftOutlined } from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Col,
  Descriptions,
  Row,
  Table,
  Tag,
  Typography,
} from "antd";
import { Link, useParams } from "react-router-dom";

import MetricCard from "@/components/MetricCard/MetricCard";
import PageHeader from "@/components/PageHeader/PageHeader";
import QueryState from "@/components/QueryState/QueryState";
import { PATHS } from "@/config/application-paths";
import { useEvaluationRun } from "@/features/evaluation/services/evaluation-services";
import { formatDateTime, humanise } from "@/utils/format";
import { formatCost, formatLatency, formatMetric } from "@/utils/metrics";

const { Paragraph, Text } = Typography;

export function EvaluationRunPage() {
  const { runId } = useParams();
  const runQuery = useEvaluationRun(runId);

  return (
    <div>
      <PageHeader
        title="Evaluation run"
        description="The stored result, the configuration that produced it, and every question's diagnosis."
        actions={
          <Link to={PATHS.evaluation}>
            <Button icon={<ArrowLeftOutlined />}>Back to evaluation</Button>
          </Link>
        }
        meta={<Tag className="m-0 font-mono text-xs">{runId}</Tag>}
      />

      <QueryState
        isPending={runQuery.isPending}
        isError={runQuery.isError}
        error={runQuery.error}
        onRetry={runQuery.refetch}
        data={runQuery.data}
        emptyText="This run was not found. It may have been removed, or the id is wrong."
      >
        {(run) => {
          const retrieval = run.metrics?.retrieval ?? {};
          const answers = run.metrics?.answers ?? null;

          return (
            <>
              {run.warnings?.length > 0 ? (
                <Alert
                  type="warning"
                  showIcon
                  className="mb-4"
                  message="Caveats recorded with this run"
                  description={
                    <ul className="ml-4 list-disc space-y-1 text-sm">
                      {run.warnings.map((warning) => (
                        <li key={warning}>{warning}</li>
                      ))}
                    </ul>
                  }
                />
              ) : null}

              <Row gutter={[16, 16]} className="mb-4">
                <Col xs={24} lg={14}>
                  <Card size="small" className="h-full shadow-soft" title="Run">
                    <Descriptions column={2} size="small" colon={false}>
                      <Descriptions.Item label="Mode">
                        <Tag className="m-0">{run.mode}</Tag>
                      </Descriptions.Item>
                      <Descriptions.Item label="Questions">
                        {run.n_questions} ({run.n_answerable} answerable,{" "}
                        {run.n_unanswerable} abstention)
                      </Descriptions.Item>
                      <Descriptions.Item label="Generator">
                        <span className="font-mono text-xs">
                          {run.generator ?? "—"}
                        </span>
                      </Descriptions.Item>
                      <Descriptions.Item label="Judge">
                        <span className="font-mono text-xs">
                          {run.judge ?? "—"}
                        </span>
                        {run.judge ? (
                          <Tag
                            className="ml-2 m-0 text-xs"
                            color={
                              run.judge_is_independent ? "green" : "orange"
                            }
                          >
                            {run.judge_is_independent
                              ? "independent"
                              : "same as generator"}
                          </Tag>
                        ) : null}
                      </Descriptions.Item>
                      <Descriptions.Item label="Latency">
                        {formatLatency(run.mean_latency_ms)} mean ·{" "}
                        {formatLatency(run.p95_latency_ms)} p95
                      </Descriptions.Item>
                      <Descriptions.Item label="Cost">
                        {formatCost(run.estimated_usd)} ({run.llm_calls} calls)
                      </Descriptions.Item>
                      <Descriptions.Item label="Run at">
                        {formatDateTime(run.run_at)}
                      </Descriptions.Item>
                      <Descriptions.Item label="Triggered by">
                        {run.triggered_by ?? "—"}
                      </Descriptions.Item>
                    </Descriptions>
                  </Card>
                </Col>
                <Col xs={24} lg={10}>
                  <Card
                    size="small"
                    className="h-full shadow-soft"
                    title="Configuration that produced it"
                    extra={
                      <Tag className="m-0 font-mono text-xs">
                        {run.config_fingerprint}
                      </Tag>
                    }
                  >
                    <div className="max-h-56 overflow-auto">
                      <Descriptions column={1} size="small" colon={false}>
                        {Object.entries(run.config ?? {}).map(
                          ([key, value]) => (
                            <Descriptions.Item key={key} label={humanise(key)}>
                              <span className="font-mono text-xs">
                                {String(value)}
                              </span>
                            </Descriptions.Item>
                          )
                        )}
                      </Descriptions>
                    </div>
                  </Card>
                </Col>
              </Row>

              <Row gutter={[12, 12]} className="mb-4">
                {[
                  "recall_at_1",
                  "recall_at_5",
                  "recall_at_10",
                  "mrr",
                  "ndcg_at_5",
                  "precision_at_5",
                ].map((key) => (
                  <Col key={key} xs={12} sm={8} lg={4}>
                    <MetricCard
                      label={humanise(key)}
                      value={retrieval[key]}
                      interval={retrieval.intervals?.[key] ?? null}
                    />
                  </Col>
                ))}
              </Row>

              {answers ? (
                <Row gutter={[12, 12]} className="mb-4">
                  {[
                    "faithfulness",
                    "citation_accuracy",
                    "answer_coverage",
                    "citation_presence",
                    "correct_abstention_rate",
                    "over_abstention_rate",
                  ].map((key) => (
                    <Col key={key} xs={12} sm={8} lg={4}>
                      <MetricCard
                        label={humanise(key)}
                        value={answers[key]}
                        inverted={key === "over_abstention_rate"}
                      />
                    </Col>
                  ))}
                </Row>
              ) : null}

              <Card className="shadow-soft" title="Per-question detail">
                <Table
                  size="small"
                  rowKey="qid"
                  dataSource={run.per_question ?? []}
                  pagination={{ pageSize: 20, showSizeChanger: false }}
                  scroll={{ x: 1100 }}
                  expandable={{
                    expandedRowRender: (record) => (
                      <div className="space-y-2 px-2 py-1">
                        {record.answer_text ? (
                          <Paragraph className="passage-text !mb-0 rounded-brand bg-soft p-3 text-sm">
                            {record.answer_text}
                          </Paragraph>
                        ) : (
                          <Text className="text-slate">
                            Retrieval-only run — no answer was generated.
                          </Text>
                        )}
                        <div className="text-xs text-slate">
                          <div>
                            retrieved:{" "}
                            <span className="font-mono">
                              {record.retrieved_chunk_ids
                                ?.slice(0, 6)
                                .join(", ") || "—"}
                            </span>
                          </div>
                          <div>
                            labelled relevant:{" "}
                            <span className="font-mono">
                              {record.relevant_chunk_ids?.join(", ") || "—"}
                            </span>
                          </div>
                          <div>
                            cited:{" "}
                            <span className="font-mono">
                              {record.cited_chunk_ids?.join(", ") || "—"}
                            </span>
                          </div>
                        </div>
                      </div>
                    ),
                  }}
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
                      title: "Category",
                      dataIndex: "category",
                      key: "category",
                      width: 112,
                      render: (category) => (
                        <Tag className="m-0 text-xs">{category}</Tag>
                      ),
                    },
                    {
                      title: "RR",
                      dataIndex: "reciprocal_rank",
                      key: "rr",
                      width: 64,
                      align: "right",
                      render: (value) => (
                        <span className="font-mono text-xs">
                          {formatMetric(value, 2)}
                        </span>
                      ),
                    },
                    {
                      title: "R@5",
                      dataIndex: "recall_at_5",
                      key: "r5",
                      width: 64,
                      align: "right",
                      render: (value) => (
                        <span className="font-mono text-xs">
                          {formatMetric(value, 2)}
                        </span>
                      ),
                    },
                    {
                      title: "Abstained",
                      dataIndex: "abstained",
                      key: "abstained",
                      width: 96,
                      align: "center",
                      render: (abstained, record) =>
                        abstained ? (
                          <Tag
                            className="m-0"
                            color={record.is_answerable ? "red" : "green"}
                          >
                            {record.is_answerable ? "wrongly" : "correctly"}
                          </Tag>
                        ) : (
                          <span className="text-xs text-slate">—</span>
                        ),
                    },
                    {
                      title: "Diagnosis",
                      dataIndex: "diagnosis",
                      key: "diagnosis",
                      width: 300,
                      render: (text) => (
                        <span className="text-xs text-slate">{text}</span>
                      ),
                    },
                  ]}
                />
              </Card>
            </>
          );
        }}
      </QueryState>
    </div>
  );
}

export default EvaluationRunPage;
