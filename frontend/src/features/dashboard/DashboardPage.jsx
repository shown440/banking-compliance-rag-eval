/**
 * Overview: what the system is, what it knows, and whether it is healthy.
 *
 * Deliberately not a wall of unexplained numbers. The one thing this
 * project argues against is reporting metrics without their conditions,
 * so the headline figures carry their source run and the panel beside
 * them states the exact active configuration.
 *
 * ব্যাখ্যা ছাড়া সংখ্যার dashboard বানানো হয়নি — এই প্রজেক্টের মূল কথাই
 * হলো শর্ত ছাড়া সংখ্যা দেখানো উচিত নয়।
 */
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  DatabaseOutlined,
  ExperimentOutlined,
  MessageOutlined,
  ThunderboltOutlined,
} from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Col,
  Descriptions,
  Row,
  Space,
  Statistic,
  Tag,
  Tooltip,
  Typography,
} from "antd";
import { Link } from "react-router-dom";

import { StatusTag } from "@/components/StatusTag/StatusTag";
import MetricCard from "@/components/MetricCard/MetricCard";
import PageHeader from "@/components/PageHeader/PageHeader";
import SyntheticBanner from "@/components/SyntheticBanner/SyntheticBanner";
import { PATHS } from "@/config/application-paths";
import {
  useCorpusStats,
  useGoldenSummary,
  useHealth,
} from "@/features/dashboard/services/dashboard-services";
import { useEvaluationRuns } from "@/features/evaluation/services/evaluation-services";
import { env } from "@/shared/config/environment";
import { formatCount, formatRelative } from "@/utils/format";

const { Paragraph, Text } = Typography;

/**
 * A dependency's state, as a tag. Colours come from `StatusTag`, which
 * is where the measured contrast pairs live.
 *
 * @param {Object} props
 * @param {string} props.label
 * @param {boolean | null | undefined} props.ok
 * @param {string} [props.detail]
 */
function DependencyTag({ label, ok, detail }) {
  if (ok === null || ok === undefined) {
    return (
      <StatusTag className="m-0" tone="neutral">
        {label}: disabled
      </StatusTag>
    );
  }
  return (
    <Tooltip title={detail}>
      <StatusTag
        className="m-0"
        tone={ok ? "success" : "danger"}
        icon={ok ? <CheckCircleOutlined /> : <CloseCircleOutlined />}
      >
        {label}
      </StatusTag>
    </Tooltip>
  );
}

export function DashboardPage() {
  const healthQuery = useHealth();
  const { data: corpusStats } = useCorpusStats();
  const { data: goldenSummary } = useGoldenSummary();
  const runsQuery = useEvaluationRuns({ page: 1, pageSize: 1 });

  const health = healthQuery.data;
  const latestRun = runsQuery.data?.items?.[0] ?? null;

  return (
    <div>
      <PageHeader
        title={`${env.brand.appName} overview`}
        description={
          <>
            {env.brand.tagline} Hybrid retrieval with mandatory citations and
            abstention, and an evaluation harness that reports what the system
            actually achieves rather than what it feels like it achieves.
          </>
        }
        meta={
          health ? (
            <Space size={8} wrap>
              <DependencyTag
                label="PostgreSQL"
                ok={health.database_reachable}
                detail={health.database}
              />
              <DependencyTag label="Redis" ok={health.redis_reachable} />
              <DependencyTag
                label={`Generator · ${health.generator}`}
                ok={health.llm_reachable}
              />
              {health.judge ? (
                <Tooltip
                  title={
                    health.judge_is_independent
                      ? "A different model from the generator. A model grading its own output prefers its own phrasing, which inflates faithfulness; pointing the judge elsewhere is the cheapest available mitigation."
                      : "The SAME model as the generator — faithfulness scores will be optimistic and must be disclosed as such."
                  }
                >
                  <StatusTag
                    className="m-0"
                    tone={health.judge_is_independent ? "success" : "warning"}
                  >
                    Judge · {health.judge}
                    {health.judge_is_independent ? "" : " (not independent)"}
                  </StatusTag>
                </Tooltip>
              ) : null}
              <Tooltip
                title={
                  health.is_zero_cost
                    ? "Every selected provider is local. This deployment cannot bill anyone."
                    : "A paid provider is selected. The cost guard projects spend before each evaluation run."
                }
              >
                <StatusTag
                  className="m-0"
                  tone={health.is_zero_cost ? "success" : "warning"}
                >
                  {health.is_zero_cost
                    ? "$0 — fully local"
                    : "billable provider"}
                </StatusTag>
              </Tooltip>
            </Space>
          ) : null
        }
      />

      {health && !health.database_reachable ? (
        <Alert
          type="error"
          showIcon
          className="mb-4"
          message="The database is unreachable"
          description={`${health.database} — start it with "docker compose up -d postgres", then apply migrations with "alembic upgrade head".`}
        />
      ) : null}

      {corpusStats?.synthetic_documents > 0 ? (
        <div className="mb-4">
          <SyntheticBanner allSynthetic={corpusStats.all_documents_synthetic} />
        </div>
      ) : null}

      {/* ── What the system knows ── */}
      <Row gutter={[16, 16]} className="mb-4">
        <Col xs={12} md={6}>
          <Card size="small" className="h-full shadow-soft">
            <Statistic
              title="Documents indexed"
              value={corpusStats?.documents ?? 0}
              prefix={<DatabaseOutlined className="text-slate" />}
            />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="h-full shadow-soft">
            <Statistic
              title={`Chunks (${corpusStats?.active_strategy ?? "—"})`}
              value={formatCount(corpusStats?.active_chunks ?? 0)}
              valueStyle={{ color: env.brand.primary }}
            />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="h-full shadow-soft">
            <Tooltip title="Hand-labelled questions with ground-truth passages. Every metric this system reports depends on these labels being right.">
              <div>
                <Statistic
                  title="Golden questions"
                  value={goldenSummary?.total ?? 0}
                />
              </div>
            </Tooltip>
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="h-full shadow-soft">
            <Tooltip title="Questions the corpus deliberately cannot answer. Without these the abstention rate is unmeasured, and a system that always answers scores identically to one that knows when to stop.">
              <div>
                <Statistic
                  title="Abstention tests"
                  value={goldenSummary?.unanswerable ?? 0}
                  valueStyle={{ color: env.status.warning }}
                  suffix={
                    goldenSummary?.total
                      ? `/ ${goldenSummary.total}`
                      : undefined
                  }
                />
              </div>
            </Tooltip>
          </Card>
        </Col>
      </Row>

      {/* ── Latest measured result ── */}
      {latestRun ? (
        <Card
          className="mb-4 shadow-soft"
          title="Latest measured result"
          extra={
            <Space size={8}>
              <Tag className="m-0">{latestRun.mode}</Tag>
              <Text className="text-xs text-slate">
                {formatRelative(latestRun.run_at)} · n={latestRun.n_questions}
              </Text>
              <Tag className="m-0 font-mono text-xs">
                {latestRun.config_fingerprint}
              </Tag>
            </Space>
          }
        >
          <Row gutter={[12, 12]}>
            <Col xs={12} sm={8} lg={6}>
              <MetricCard
                label="Recall@5"
                value={latestRun.recall_at_5}
                meaning="Was a relevant passage within the top 5 handed to the model? This bounds answer quality."
              />
            </Col>
            <Col xs={12} sm={8} lg={6}>
              <MetricCard
                label="MRR"
                value={latestRun.mrr}
                meaning="How high the first relevant passage ranks."
              />
            </Col>
            <Col xs={12} sm={8} lg={6}>
              <MetricCard
                label="nDCG@5"
                value={latestRun.ndcg_at_5}
                meaning="Ranking quality against the ideal ordering."
              />
            </Col>
            <Col xs={12} sm={8} lg={6}>
              <MetricCard
                label="Citation accuracy"
                value={latestRun.citation_accuracy}
                meaning="Share of cited passages that are genuinely relevant. EXACT — set membership, no model involved. The answer metric to trust."
              />
            </Col>
          </Row>
          <Paragraph className="!mb-0 mt-3 text-xs text-slate">
            Reported with the configuration fingerprint that produced it. A
            metric without its conditions is not a result.{" "}
            {/*
              Underlined at rest, not only on hover: this link sits inside
              a sentence, and colour alone is not a distinction a reader
              with low colour vision can use (WCAG 1.4.1). The standalone
              links elsewhere use `hover:underline`, which is fine for
              them — axe only flags a link inside a text block.

              এই লিংকটা বাক্যের ভেতরে, তাই শুধু রঙে আলাদা করা চলে না
              (WCAG 1.4.1) — hover নয়, শুরু থেকেই underline থাকে।
            */}
            <Link
              to={PATHS.evaluation}
              className="text-brand"
              // Inline, not a Tailwind `underline` utility: Ant Design
              // injects its `a { text-decoration: none }` reset at
              // runtime, so it lands after the utility sheet and wins.
              // The alternative is the global `linkDecoration` token,
              // which would underline every link in the product to fix
              // one sentence.
              //
              // Tailwind-এর utility নয়, inline: antd তার reset runtime-এ
              // বসায়, তাই সেটা পরে এসে জিতে যায়।
              style={{ textDecoration: "underline", textUnderlineOffset: 2 }}
            >
              Full report and run history
            </Link>
            .
          </Paragraph>
        </Card>
      ) : (
        <Alert
          type="info"
          showIcon
          className="mb-4"
          message="No evaluation has been run yet"
          description={
            <span>
              The retrieval-only evaluation is free and takes seconds.{" "}
              {/* Also in a sentence, so underlined for the same reason. */}
              <Link
                to={PATHS.evaluation}
                className="text-brand"
                style={{ textDecoration: "underline", textUnderlineOffset: 2 }}
              >
                Run it
              </Link>{" "}
              to see what this system actually achieves.
            </span>
          }
        />
      )}

      <Row gutter={[16, 16]}>
        {/* ── Active configuration ── */}
        <Col xs={24} lg={12}>
          <Card
            className="h-full shadow-soft"
            title="Active configuration"
            extra={
              <Link to={PATHS.settings} className="text-xs text-brand">
                full detail
              </Link>
            }
          >
            {health ? (
              <Descriptions column={1} size="small" colon={false}>
                <Descriptions.Item label="Retrieval">
                  {health.hybrid_retrieval ? (
                    <StatusTag className="m-0" tone="success">
                      hybrid · dense + {health.sparse_retriever}
                    </StatusTag>
                  ) : (
                    <Tag className="m-0">dense only</Tag>
                  )}
                </Descriptions.Item>
                <Descriptions.Item label="Reranking">
                  {health.reranking ? (
                    <span className="font-mono text-xs">
                      {health.reranker_model}
                    </span>
                  ) : (
                    <Tag className="m-0">off</Tag>
                  )}
                </Descriptions.Item>
                <Descriptions.Item label="Chunking">
                  <Tag className="m-0">{health.chunking_strategy}</Tag>
                </Descriptions.Item>
                <Descriptions.Item label="Embeddings">
                  <span className="font-mono text-xs">
                    {health.embedding_model} · {health.embedding_dim}d
                  </span>
                </Descriptions.Item>
                <Descriptions.Item label="Vector store">
                  <Tag className="m-0">{health.vector_store}</Tag>
                </Descriptions.Item>
                <Descriptions.Item label="Version">
                  <span className="font-mono text-xs">
                    v{health.version} · {health.app_env}
                  </span>
                </Descriptions.Item>
              </Descriptions>
            ) : (
              <Text className="text-slate">Loading…</Text>
            )}
          </Card>
        </Col>

        {/* ── Where to go ── */}
        <Col xs={24} lg={12}>
          <Card className="h-full shadow-soft" title="Start here">
            <Space direction="vertical" size={12} className="w-full">
              <div>
                <Link to={PATHS.ask}>
                  <Button
                    icon={<MessageOutlined />}
                    block
                    className="!text-left"
                  >
                    Ask a compliance question
                  </Button>
                </Link>
                <Text className="mt-1 block text-xs text-slate">
                  Every answer carries citations resolved to real passages, or
                  the system declines.
                </Text>
              </div>

              {env.features.retrievalLab ? (
                <div>
                  <Link to={PATHS.retrievalLab}>
                    <Button
                      icon={<ThunderboltOutlined />}
                      block
                      className="!text-left"
                    >
                      Retrieval Lab — compare the retrievers
                    </Button>
                  </Link>
                  <Text className="mt-1 block text-xs text-slate">
                    Try “Circular 26 of 2019”: dense retrieval ranks a passage
                    about a <em>different</em> circular first, and only lexical
                    matching finds the right one. That is the hybrid argument,
                    reproducible in one click.
                  </Text>
                </div>
              ) : null}

              {env.features.ablation ? (
                <div>
                  <Link to={PATHS.ablation}>
                    <Button
                      icon={<ExperimentOutlined />}
                      block
                      className="!text-left"
                    >
                      Ablation study — which choices earned their place
                    </Button>
                  </Link>
                  <Text className="mt-1 block text-xs text-slate">
                    Seven configurations, a paired permutation test against the
                    baseline, and an explicit minimum detectable effect so a
                    null result is distinguishable from an underpowered one.
                  </Text>
                </div>
              ) : null}
            </Space>
          </Card>
        </Col>
      </Row>
    </div>
  );
}

export default DashboardPage;
