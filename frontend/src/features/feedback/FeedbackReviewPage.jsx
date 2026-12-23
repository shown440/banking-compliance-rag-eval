/**
 * The review queue: where a complaint becomes a measurement.
 *
 * This screen exists because the alternative — promoting feedback
 * automatically — would make every published metric rest on whatever
 * readers felt about answers. An unreviewed label is worse than no label:
 * it still resolves, it still scores, and it scores the wrong thing.
 *
 * The promotion form is the same one the Golden Set screen uses, with the
 * question locked. Two forms for one dataset would eventually disagree
 * about what a valid label is, and the one used less often would be the
 * one that was wrong.
 *
 * স্বয়ংক্রিয়ভাবে promote করলে প্রতিটা প্রকাশিত সংখ্যা পাঠকের মতামতের উপর
 * দাঁড়াত। promotion form সেটাই যেটা Golden Set স্ক্রিন ব্যবহার করে — দুটো
 * আলাদা form থাকলে একসময় তারা "বৈধ label" নিয়ে দ্বিমত করত।
 */
import { CheckOutlined, StopOutlined } from "@ant-design/icons";
import {
  Alert,
  Card,
  Col,
  Drawer,
  Row,
  Radio,
  Space,
  Statistic,
  Table,
  Tag,
  Tooltip,
  Typography,
  message,
} from "antd";
import { useState } from "react";

import { StatusTag } from "@/components/StatusTag/StatusTag";
import CopyText from "@/components/CopyText/CopyText";
import PageHeader from "@/components/PageHeader/PageHeader";
import QueryState from "@/components/QueryState/QueryState";
import RoleGuard from "@/components/RoleGuard/RoleGuard";
import {
  useDismissFeedback,
  useFeedbackQueue,
  usePromoteFeedback,
} from "@/features/feedback/services/feedback-services";
import GoldenQuestionForm from "@/features/golden-set/components/GoldenQuestionForm";
import { env } from "@/shared/config/environment";
import { formatDateTime } from "@/utils/format";

const { Paragraph, Text } = Typography;

/** What each verdict tells a reviewer about where to look. */
const VERDICT_TAG = {
  helpful: { color: "green", hint: "Correct and complete." },
  wrong: {
    color: "red",
    hint: "Says something the documents do not — a generation or grounding defect.",
  },
  incomplete: {
    color: "orange",
    hint: "Missing part of the answer. Usually the passage holding the rest was never retrieved.",
  },
};

const STATUS_OPTIONS = [
  { value: "new", label: "Awaiting review" },
  { value: "promoted", label: "Promoted" },
  { value: "dismissed", label: "Dismissed" },
];

export function FeedbackReviewPage() {
  const [filters, setFilters] = useState({
    status: "new",
    page: 1,
    pageSize: env.table.pageSize,
  });
  const [promoting, setPromoting] = useState(null);

  const queueQuery = useFeedbackQueue(filters);
  const promoteMutation = usePromoteFeedback();
  const dismissMutation = useDismissFeedback();

  const items = queueQuery.data?.items ?? [];
  const total = queueQuery.data?.meta?.total ?? 0;
  const stale = items.filter((item) => !item.matches_current_config).length;

  /** @param {Object} values From the shared golden-question form. */
  const handlePromote = (values) => {
    promoteMutation.mutate(
      {
        id: promoting.id,
        relevantChunkIds: values.relevant_chunk_ids ?? [],
        relevantDocIds: values.relevant_doc_ids ?? [],
        expectedAnswerPoints: values.expected_answer_points ?? [],
        isAnswerable: values.is_answerable !== false,
        category: values.category,
        difficulty: values.difficulty,
        notes: values.notes ?? "",
      },
      {
        onSuccess: (data) => {
          message.success(
            `Promoted to ${data?.question?.qid ?? "a golden question"}. The next evaluation measures whether this is still wrong.`
          );
          setPromoting(null);
        },
        onError: (error) =>
          message.error(error?.message ?? "Promotion failed."),
      }
    );
  };

  /** @param {Object} record */
  const handleDismiss = (record) => {
    dismissMutation.mutate(
      { id: record.id },
      {
        onSuccess: () =>
          message.success(
            "Dismissed. The record is kept, so the same complaint is not reviewed twice."
          ),
        onError: (error) =>
          message.error(error?.message ?? "Dismissal failed."),
      }
    );
  };

  const columns = [
    {
      title: "Submitted",
      dataIndex: "created_at",
      key: "created_at",
      width: 150,
      render: (value, record) => (
        <Space direction="vertical" size={0}>
          <Text className="text-xs">{formatDateTime(value)}</Text>
          <Text className="text-xs text-slate">{record.submitted_by}</Text>
        </Space>
      ),
    },
    {
      title: "Verdict",
      dataIndex: "verdict",
      key: "verdict",
      width: 120,
      render: (verdict, record) => {
        const meta = VERDICT_TAG[verdict] ?? { color: "default", hint: "" };
        return (
          <Space direction="vertical" size={4}>
            <Tooltip title={meta.hint}>
              <Tag color={meta.color} className="m-0">
                {verdict}
              </Tag>
            </Tooltip>
            {record.abstained ? (
              <Tooltip title="The system declined. A complaint about an abstention is a different defect from a complaint about an answer, and over-abstention is measured separately.">
                <Tag className="m-0">abstained</Tag>
              </Tooltip>
            ) : null}
          </Space>
        );
      },
    },
    {
      title: "Question and comment",
      dataIndex: "question",
      key: "question",
      render: (question, record) => (
        <div className="min-w-0">
          <Text className="text-sm">{question}</Text>
          {record.comment ? (
            <Paragraph className="!mb-0 text-xs italic text-slate">
              “{record.comment}”
            </Paragraph>
          ) : null}
          {record.answer_text ? (
            <Paragraph
              className="!mb-0 mt-1 text-xs text-slate"
              ellipsis={{ rows: 2, expandable: true, symbol: "more" }}
            >
              {record.answer_text}
            </Paragraph>
          ) : null}
        </div>
      ),
    },
    {
      title: (
        <Tooltip title="What retrieval returned, in order. These are CANDIDATE labels only — retrieval returning a passage is not evidence that the passage answers the question.">
          <span>Candidates</span>
        </Tooltip>
      ),
      dataIndex: "retrieved_chunk_ids",
      key: "retrieved",
      width: 200,
      render: (chunkIds, record) =>
        chunkIds.length === 0 ? (
          <span className="text-xs text-slate">—</span>
        ) : (
          <Space direction="vertical" size={2}>
            {chunkIds.slice(0, 5).map((chunkId) => (
              <Space key={chunkId} size={4}>
                <CopyText value={chunkId} />
                {record.cited_chunk_ids.includes(chunkId) ? (
                  <Tooltip title="Cited by the answer.">
                    <Tag className="m-0 text-xs">cited</Tag>
                  </Tooltip>
                ) : null}
              </Space>
            ))}
          </Space>
        ),
    },
    {
      title: "Reproducible",
      dataIndex: "matches_current_config",
      key: "matches",
      width: 130,
      align: "center",
      render: (matches, record) =>
        matches ? (
          <Tooltip
            title={`Configuration ${record.config_fingerprint || "not stated"}`}
          >
            <StatusTag className="m-0" tone="success">
              current config
            </StatusTag>
          </Tooltip>
        ) : (
          <Tooltip title="Produced under a configuration nobody runs any more. The defect may already be gone, and promoting it would label a question against an answer that cannot be reproduced.">
            <Tag color="default" className="m-0">
              stale config
            </Tag>
          </Tooltip>
        ),
    },
    {
      title: "",
      key: "actions",
      width: 180,
      fixed: "right",
      render: (_, record) =>
        record.status === "new" ? (
          <RoleGuard minimumRole="reviewer">
            <Space size={4}>
              <Tooltip title="Turn this into a golden question with reviewed labels.">
                <a onClick={() => setPromoting(record)}>
                  <CheckOutlined /> Promote
                </a>
              </Tooltip>
              <Tooltip title="Reviewed and not a defect. The record is kept.">
                <a onClick={() => handleDismiss(record)}>
                  <StopOutlined /> Dismiss
                </a>
              </Tooltip>
            </Space>
          </RoleGuard>
        ) : record.promoted_qid ? (
          <Space direction="vertical" size={0}>
            <Text className="font-mono text-xs">{record.promoted_qid}</Text>
            <Text className="text-xs text-slate">by {record.reviewed_by}</Text>
          </Space>
        ) : (
          <Text className="text-xs text-slate">
            dismissed by {record.reviewed_by}
          </Text>
        ),
    },
  ];

  return (
    <RoleGuard minimumRole="reviewer" showMessage>
      <div>
        <PageHeader
          title="Answer feedback"
          description={
            <>
              Where the evaluation set grows from use. A reader marks an answer
              wrong; a reviewer decides whether it becomes a golden question.
              Promotion is deliberate and manual — an unreviewed label still
              resolves and still scores, so it would quietly change the meaning
              of every published metric.
            </>
          }
        />

        <Row gutter={[16, 16]} className="mb-4">
          <Col xs={12} md={6}>
            <Card className="shadow-soft">
              <Statistic title="In this view" value={total} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="shadow-soft">
              <Statistic
                title="Not reproducible"
                value={stale}
                valueStyle={
                  stale > 0 ? { color: env.status.warning } : undefined
                }
              />
            </Card>
          </Col>
        </Row>

        <Card className="shadow-soft">
          <div className="mb-3">
            {/* Radio.Group, not Segmented: antd's Segmented nests inputs
                inside its own role="radiogroup", which axe reports as
                aria-required-children. This renders the same control and
                is announced correctly. */}
            <Radio.Group
              aria-label="Filter feedback by status"
              optionType="button"
              buttonStyle="solid"
              options={STATUS_OPTIONS}
              value={filters.status}
              onChange={(event) =>
                setFilters((current) => ({
                  ...current,
                  status: event.target.value,
                  page: 1,
                }))
              }
            />
          </div>

          <QueryState
            isPending={queueQuery.isPending}
            isError={queueQuery.isError}
            error={queueQuery.error}
            onRetry={queueQuery.refetch}
            data={items}
            isEmpty={items.length === 0}
            emptyText={
              filters.status === "new"
                ? "Nothing awaiting review. Feedback appears here as soon as a reader submits a verdict on the Ask screen."
                : "Nothing in this state yet."
            }
          >
            {() => (
              <Table
                rowKey="id"
                size="small"
                columns={columns}
                dataSource={items}
                scroll={{ x: 1100 }}
                pagination={{
                  current: filters.page,
                  pageSize: filters.pageSize,
                  total,
                  showSizeChanger: false,
                  onChange: (page) =>
                    setFilters((current) => ({ ...current, page })),
                }}
              />
            )}
          </QueryState>
        </Card>

        <Drawer
          title="Promote to a golden question"
          width={640}
          open={Boolean(promoting)}
          onClose={() => setPromoting(null)}
          destroyOnHidden
        >
          {promoting ? (
            <>
              <Alert
                type="info"
                showIcon
                className="mb-4"
                message="The candidates are not the labels"
                description="Retrieval returning a passage is not evidence that the passage answers the question. Open each candidate and label only the passages that actually contain the answer — a label built from what retrieval returned would score the system against its own output, and this question would be one it already passes."
              />
              {promoting.retrieved_chunk_ids.length > 0 ? (
                <div className="mb-4">
                  <Text className="mb-2 block text-xs font-medium uppercase tracking-wide text-slate">
                    Candidates, in the order retrieval returned them
                  </Text>
                  <Space direction="vertical" size={2}>
                    {promoting.retrieved_chunk_ids.map((chunkId) => (
                      <CopyText key={chunkId} value={chunkId} />
                    ))}
                  </Space>
                </div>
              ) : null}
              <GoldenQuestionForm
                questionReadOnly
                submitLabel="Promote"
                isSaving={promoteMutation.isPending}
                onSubmit={handlePromote}
                initialValues={{
                  question: promoting.question,
                  is_answerable: !promoting.abstained,
                  category: "general",
                  difficulty: "medium",
                  relevant_chunk_ids: [],
                  relevant_doc_ids: [],
                  expected_answer_points: [],
                  notes: promoting.comment,
                }}
              />
            </>
          ) : null}
        </Drawer>
      </div>
    </RoleGuard>
  );
}

export default FeedbackReviewPage;
