/**
 * The Retrieval Lab — the system's debugging surface.
 *
 * Runs one query through the dense retriever, the lexical retriever, and
 * the fused hybrid ranking, and shows all three side by side along with
 * what each method found that the other missed.
 *
 * Why this screen exists: when an answer is wrong, three completely
 * different failures look identical from the outside —
 *
 *     the passage was never retrieved      → corpus, chunking, or labels
 *     retrieved but ranked below the cut   → fusion or reranking
 *     retrieved at rank 1 and ignored      → the prompt or the model
 *
 * Each has a different fix. Without per-retriever provenance you are
 * guessing between them, and replacing guesswork with measurement is the
 * entire argument of this project.
 *
 * একটা উত্তর ভুল হলে তিনটা আলাদা কারণ বাইরে থেকে একই দেখায়, আর তিনটার
 * সমাধান আলাদা। provenance ছাড়া শুধু অনুমান করা যায় — আর অনুমান বাদ
 * দেওয়াই এই প্রজেক্টের মূল কথা।
 */
import { ExperimentOutlined, SearchOutlined } from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  Form,
  Input,
  Row,
  Space,
  Statistic,
  Table,
  Tag,
  Tooltip,
  Typography,
} from "antd";

import CopyText from "@/components/CopyText/CopyText";
import FoundByTag from "@/components/FoundByTag/FoundByTag";
import PageHeader from "@/components/PageHeader/PageHeader";
import { useRetrievePassages } from "@/features/ask/services/ask-services";
import { env } from "@/shared/config/environment";
import { flatten, truncate } from "@/utils/format";
import { formatLatency } from "@/utils/metrics";

const { Paragraph, Text } = Typography;

/**
 * Queries chosen to demonstrate each retriever's blind spot.
 */
const DEMO_QUERIES = [
  {
    label: "Exact reference",
    query: "Circular 26 of 2019",
    note: "The case for hybrid retrieval. Dense embeddings place 'Circular 26' next to 'Circular 19' because the semantic distance between two circular numbers is nearly nil — while the legal distance is total. Watch which retriever finds the passage that actually cites it.",
  },
  {
    label: "Section identifier",
    query: "Section 4.3 suspicious transaction report",
    note: "A dotted section number is an exact-match problem, which is what the lexical tokenizer preserves and embeddings blur.",
  },
  {
    label: "Pure paraphrase",
    query: "obligation to report large cash movements",
    note: "The opposite case: no shared vocabulary with the source text, so dense retrieval should win and lexical should struggle.",
  },
  {
    label: "Defined term",
    query: "structuring",
    note: "A single defined term — both retrievers should agree, and RRF should reward that agreement.",
  },
];

/**
 * Table columns for one ranked list.
 *
 * @param {boolean} showRerank
 * @returns {Array<Object>}
 */
function buildColumns(showRerank) {
  const columns = [
    {
      title: "#",
      dataIndex: "final_rank",
      key: "rank",
      width: 48,
      align: "right",
      render: (rank) => <span className="font-mono text-xs">{rank}</span>,
    },
    {
      title: "Found by",
      key: "found_by",
      width: 128,
      render: (_value, record) => (
        <FoundByTag
          foundBy={record.found_by}
          denseRank={record.dense_rank}
          sparseRank={record.sparse_rank}
        />
      ),
    },
    {
      title: "Passage",
      key: "passage",
      render: (_value, record) => (
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <Text strong className="text-xs">
              {record.chunk.doc_title}
            </Text>
            {record.chunk.section ? (
              <Tag className="m-0 text-xs">§{record.chunk.section}</Tag>
            ) : null}
          </div>
          <Paragraph className="!mb-1 text-xs text-slate">
            {truncate(flatten(record.chunk.text), 140)}
          </Paragraph>
          <CopyText value={record.chunk.chunk_id} />
        </div>
      ),
    },
    {
      title: (
        <Tooltip title="The score from the stage that produced this ranking: cosine similarity for dense, ts_rank/BM25 for lexical, and the RRF value for the fused list.">
          <span>Score</span>
        </Tooltip>
      ),
      dataIndex: "score",
      key: "score",
      width: 96,
      align: "right",
      render: (score) => (
        <span className="font-mono text-xs">{score?.toFixed(4) ?? "—"}</span>
      ),
    },
  ];

  if (showRerank) {
    columns.push({
      title: (
        <Tooltip title="Cross-encoder score, sigmoid-normalised to 0–1. This is the value the abstention floor is compared against.">
          <span>Rerank</span>
        </Tooltip>
      ),
      dataIndex: "rerank_score",
      key: "rerank",
      width: 88,
      align: "right",
      render: (score) =>
        score === null || score === undefined ? (
          <span className="text-xs text-slate">—</span>
        ) : (
          <span className="font-mono text-xs font-semibold">
            {score.toFixed(3)}
          </span>
        ),
    });
  }

  return columns;
}

export function RetrievalLabPage() {
  const [form] = Form.useForm();
  const retrieveMutation = useRetrievePassages();
  const result = retrieveMutation.data;
  const comparison = result?.comparison;

  /** @param {{ question: string }} values */
  const handleSubmit = (values) => {
    retrieveMutation.mutate({
      question: values.question.trim(),
      compare: true,
      topK: 8,
    });
  };

  /** @param {string} query */
  const runDemo = (query) => {
    form.setFieldsValue({ question: query });
    retrieveMutation.mutate({ question: query, compare: true, topK: 8 });
  };

  return (
    <div>
      <PageHeader
        title="Retrieval Lab"
        description={
          <>
            One query, three rankings: dense, lexical, and the fused hybrid. No
            language model is involved, so this is free and fast — which is
            exactly why it is the right tool for tuning retrieval.
          </>
        }
      />

      <Card className="mb-4 shadow-soft">
        <Form form={form} layout="vertical" onFinish={handleSubmit}>
          <Form.Item
            name="question"
            label="Query"
            rules={[{ required: true, message: "Enter a query." }]}
          >
            <Input
              size="large"
              placeholder="Circular 26 of 2019"
              prefix={<SearchOutlined className="text-slate" />}
              onPressEnter={() => form.submit()}
            />
          </Form.Item>
          <Space size={12} wrap>
            <Button
              type="primary"
              htmlType="submit"
              icon={<ExperimentOutlined />}
              loading={retrieveMutation.isPending}
            >
              Compare retrievers
            </Button>
            {DEMO_QUERIES.map((demo) => (
              <Tooltip key={demo.label} title={demo.note}>
                <Button
                  size="small"
                  onClick={() => runDemo(demo.query)}
                  disabled={retrieveMutation.isPending}
                >
                  {demo.label}
                </Button>
              </Tooltip>
            ))}
          </Space>
        </Form>
      </Card>

      {retrieveMutation.isError ? (
        <Alert
          type="error"
          showIcon
          className="mb-4"
          message="Retrieval failed"
          description={retrieveMutation.error?.message}
        />
      ) : null}

      {comparison ? (
        <>
          {/* ── The finding, stated before the tables ── */}
          <Row gutter={[16, 16]} className="mb-4">
            <Col xs={24} sm={8}>
              <Card size="small" className="h-full shadow-soft">
                <Statistic
                  title="Only the lexical retriever found"
                  value={comparison.sparse_only_wins.length}
                  valueStyle={{ color: env.found.sparse }}
                  suffix={
                    <span className="text-sm text-slate">
                      {comparison.sparse_only_wins.length === 1
                        ? "passage"
                        : "passages"}
                    </span>
                  }
                />
                <Text className="text-xs text-slate">
                  Usually exact references — circular numbers, section ids —
                  that embeddings place near unrelated ones.
                </Text>
              </Card>
            </Col>
            <Col xs={24} sm={8}>
              <Card size="small" className="h-full shadow-soft">
                <Statistic
                  title="Only the dense retriever found"
                  value={comparison.dense_only_wins.length}
                  valueStyle={{ color: env.found.dense }}
                  suffix={
                    <span className="text-sm text-slate">
                      {comparison.dense_only_wins.length === 1
                        ? "passage"
                        : "passages"}
                    </span>
                  }
                />
                <Text className="text-xs text-slate">
                  Paraphrases with no shared vocabulary, which lexical matching
                  cannot reach.
                </Text>
              </Card>
            </Col>
            <Col xs={24} sm={8}>
              <Card size="small" className="h-full shadow-soft">
                <Statistic
                  title="Retrieval time"
                  value={formatLatency(result.retrieval_ms)}
                  valueStyle={{ color: env.brand.primary }}
                />
                <Text className="text-xs text-slate">
                  Three rankings, no inference. This is why retrieval-only
                  evaluation is free.
                </Text>
              </Card>
            </Col>
          </Row>

          {comparison.sparse_only_wins.length > 0 ? (
            <Alert
              type="info"
              showIcon
              className="mb-4"
              message="This is the hybrid-retrieval argument, measured"
              description={
                <span>
                  The dense retriever missed{" "}
                  {comparison.sparse_only_wins.length} passage(s) that lexical
                  matching found:{" "}
                  <span className="font-mono text-xs">
                    {comparison.sparse_only_wins.join(", ")}
                  </span>
                  . Fusing the two rankings recovers them, which is why the
                  ablation study reports hybrid retrieval separately from
                  dense-only.
                </span>
              }
            />
          ) : null}

          <Row gutter={[16, 16]}>
            <Col xs={24} xl={8}>
              <Card
                size="small"
                className="shadow-soft"
                title={
                  <span style={{ color: env.found.dense }}>
                    Dense only (semantic)
                  </span>
                }
              >
                <Table
                  size="small"
                  rowKey={(record) => record.chunk.chunk_id}
                  dataSource={comparison.dense_only}
                  columns={buildColumns(false)}
                  pagination={false}
                  scroll={{ x: true }}
                />
              </Card>
            </Col>
            <Col xs={24} xl={8}>
              <Card
                size="small"
                className="shadow-soft"
                title={
                  <span style={{ color: env.found.sparse }}>
                    Lexical only (exact terms)
                  </span>
                }
              >
                {comparison.sparse_only.length === 0 ? (
                  <Empty
                    image={Empty.PRESENTED_IMAGE_SIMPLE}
                    description="No lexical matches. No query term appears in any passage — which is exactly the case dense retrieval exists to cover."
                  />
                ) : (
                  <Table
                    size="small"
                    rowKey={(record) => record.chunk.chunk_id}
                    dataSource={comparison.sparse_only}
                    columns={buildColumns(false)}
                    pagination={false}
                    scroll={{ x: true }}
                  />
                )}
              </Card>
            </Col>
            <Col xs={24} xl={8}>
              <Card
                size="small"
                className="shadow-soft"
                title={
                  <span style={{ color: env.found.both }}>
                    Hybrid (RRF-fused)
                  </span>
                }
              >
                <Table
                  size="small"
                  rowKey={(record) => record.chunk.chunk_id}
                  dataSource={comparison.hybrid}
                  columns={buildColumns(true)}
                  pagination={false}
                  scroll={{ x: true }}
                />
              </Card>
            </Col>
          </Row>

          <Card className="mt-4 shadow-soft" title="How to read this">
            <Row gutter={[24, 16]}>
              <Col xs={24} md={12}>
                <Paragraph className="!mb-2 text-sm">
                  <Text strong>Why fusion uses ranks, not scores.</Text> The
                  lexical scores above are unbounded and corpus-dependent; the
                  dense scores are cosine similarities in [-1, 1]. Adding them
                  would need normalisation that must be re-tuned whenever the
                  corpus changes. Reciprocal Rank Fusion uses only the
                  positions, which are scale-free:
                </Paragraph>
                <pre className="rounded-brand bg-soft p-3 text-xs">
                  RRF(d) = Σ 1 / (k + rank_i(d))
                </pre>
                <Paragraph className="!mb-0 text-sm text-slate">
                  A passage found by both retrievers accumulates two terms, so
                  agreement between independent methods is treated as evidence.
                  That is visible above: the fused list puts “both” passages
                  first.
                </Paragraph>
              </Col>
              <Col xs={24} md={12}>
                <Paragraph className="!mb-2 text-sm">
                  <Text strong>What this diagnoses.</Text> When an answer is
                  wrong, this screen distinguishes three failures that look the
                  same from outside:
                </Paragraph>
                <ul className="ml-4 list-disc space-y-1 text-sm text-slate">
                  <li>
                    the passage appears in <em>no</em> list — a corpus, chunking
                    or labelling problem
                  </li>
                  <li>
                    it appears but ranks below the cut-off — a fusion or
                    reranking problem
                  </li>
                  <li>
                    it ranks first and the answer still ignored it — a prompt or
                    model problem
                  </li>
                </ul>
                <Paragraph className="!mb-0 mt-2 text-sm text-slate">
                  Three different fixes. Guessing between them is what this
                  screen removes.
                </Paragraph>
              </Col>
            </Row>
          </Card>
        </>
      ) : (
        !retrieveMutation.isPending && (
          <Card className="shadow-soft">
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="Run a query to compare the retrievers. Start with “Exact reference” — it shows the failure mode hybrid retrieval exists to fix."
            />
          </Card>
        )
      )}
    </div>
  );
}

export default RetrievalLabPage;
