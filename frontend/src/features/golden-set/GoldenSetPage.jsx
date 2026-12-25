/**
 * The golden dataset: the labels every published number rests on.
 *
 * The validation banner is the most important element on this screen. It
 * answers "do these labels still resolve against the live index?", which
 * is the question behind the most common evaluation bug in RAG work:
 * changing the chunking strategy changes every chunk id, so labels stop
 * matching, recall silently collapses, and the natural conclusion is that
 * the retriever regressed. It did not — the labels did.
 *
 * এই স্ক্রিনের সবচেয়ে গুরুত্বপূর্ণ অংশ validation banner। chunking strategy
 * বদলালে সব chunk_id বদলায়, label আর মেলে না, recall শূন্যের দিকে নামে —
 * আর মনে হয় retriever নষ্ট হয়েছে। আসলে label পুরোনো হয়ে গেছে।
 */
import {
  CheckCircleOutlined,
  CloudDownloadOutlined,
  CloudUploadOutlined,
  DeleteOutlined,
  EditOutlined,
  PlusOutlined,
  WarningOutlined,
} from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Col,
  Modal,
  Popconfirm,
  Row,
  Select,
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
import RoleGuard from "@/components/RoleGuard/RoleGuard";
import GoldenQuestionForm from "@/features/golden-set/components/GoldenQuestionForm";
import {
  useCreateGoldenQuestion,
  useDeleteGoldenQuestion,
  useGoldenQuestions,
  useSyncGolden,
  useUpdateGoldenQuestion,
} from "@/features/evaluation/services/evaluation-services";
import { useGoldenSummary } from "@/features/dashboard/services/dashboard-services";
import { env } from "@/shared/config/environment";
import { formatPercent } from "@/utils/metrics";

const { Paragraph, Text } = Typography;

export function GoldenSetPage() {
  const [filters, setFilters] = useState({
    page: 1,
    pageSize: env.table.pageSize,
    category: undefined,
  });
  const [editing, setEditing] = useState(null);
  const [isFormOpen, setIsFormOpen] = useState(false);

  const questionsQuery = useGoldenQuestions(filters);
  const { data: summary } = useGoldenSummary();
  const createMutation = useCreateGoldenQuestion();
  const updateMutation = useUpdateGoldenQuestion();
  const deleteMutation = useDeleteGoldenQuestion();
  const syncMutation = useSyncGolden();

  const validation = questionsQuery.data?.validation;

  /** @param {Object} values */
  const handleSave = (values) => {
    const mutation = editing ? updateMutation : createMutation;
    const payload = editing ? { qid: editing.qid, ...values } : values;
    mutation.mutate(payload, {
      onSuccess: (data) => {
        message.success(
          editing
            ? `Updated ${editing.qid}`
            : `Added ${data?.question?.qid ?? "question"}`
        );
        if (data?.resolves_against_index === false) {
          message.warning(
            "At least one referenced chunk id does not exist in the live index. This label will score zero recall until it is corrected."
          );
        }
        setIsFormOpen(false);
        setEditing(null);
      },
      onError: (error) => message.error(error?.message ?? "Save failed."),
    });
  };

  /**
   * Delete one label.
   *
   * Behind a confirmation, and the confirmation names the consequence
   * rather than asking "are you sure": removing a label changes the
   * denominator of every metric this project reports, and the row cannot
   * be reconstructed from the index — only re-labelled by a person.
   *
   * নিশ্চিত করার আগে পরিণতিটা বলা হয়: label মুছলে প্রকাশিত প্রতিটা
   * সংখ্যার হর বদলে যায়, আর সারিটা index থেকে ফিরিয়ে আনা যায় না।
   *
   * @param {string} qid
   */
  const handleDelete = (qid) => {
    deleteMutation.mutate(qid, {
      onSuccess: () => message.success(`Deleted ${qid}`),
      onError: (error) => message.error(error?.message ?? "Delete failed."),
    });
  };

  /** @param {"file_to_db" | "db_to_file"} direction */
  const handleSync = (direction) => {
    syncMutation.mutate(direction, {
      onSuccess: (data) => {
        message.success(
          direction === "file_to_db"
            ? `Imported from JSONL: ${data.created} created, ${data.updated} updated`
            : `Exported ${data.written} questions to ${data.path}`
        );
      },
      onError: (error) => message.error(error?.message ?? "Sync failed."),
    });
  };

  const columns = [
    {
      title: "qid",
      dataIndex: "qid",
      key: "qid",
      width: 72,
      fixed: "left",
      render: (qid) => <span className="font-mono text-xs">{qid}</span>,
    },
    {
      title: "Question",
      dataIndex: "question",
      key: "question",
      render: (question, record) => (
        <div className="min-w-0">
          <Text className="text-sm">{question}</Text>
          {record.notes ? (
            <Paragraph className="!mb-0 text-xs italic text-slate">
              {record.notes}
            </Paragraph>
          ) : null}
        </div>
      ),
    },
    {
      title: "Answerable",
      dataIndex: "is_answerable",
      key: "answerable",
      width: 112,
      align: "center",
      render: (isAnswerable) =>
        isAnswerable ? (
          <StatusTag className="m-0" tone="success">
            yes
          </StatusTag>
        ) : (
          <Tooltip title="A deliberate abstention test. The corpus cannot answer it, and the system is measured on whether it correctly declines.">
            <StatusTag className="m-0" tone="warning">
              abstention test
            </StatusTag>
          </Tooltip>
        ),
    },
    {
      title: "Relevant chunks",
      dataIndex: "relevant_chunk_ids",
      key: "chunks",
      width: 210,
      render: (chunkIds) =>
        chunkIds.length === 0 ? (
          <span className="text-xs text-slate">—</span>
        ) : (
          <Space direction="vertical" size={2}>
            {chunkIds.map((chunkId) => (
              <CopyText key={chunkId} value={chunkId} />
            ))}
          </Space>
        ),
    },
    {
      title: (
        <Tooltip title="Exact strings a correct answer must contain. Coverage scoring is a deterministic substring check — free and reproducible, but paraphrase-blind, which is why these must be the literal figures or defined terms.">
          <span>Expected points</span>
        </Tooltip>
      ),
      dataIndex: "expected_answer_points",
      key: "points",
      width: 180,
      render: (points) =>
        points.length === 0 ? (
          <span className="text-xs text-slate">—</span>
        ) : (
          <Space size={4} wrap>
            {points.map((point) => (
              <Tag key={point} className="m-0 font-mono text-xs">
                {point}
              </Tag>
            ))}
          </Space>
        ),
    },
    {
      title: "Category",
      dataIndex: "category",
      key: "category",
      width: 120,
      render: (category) => <Tag className="m-0">{category}</Tag>,
    },
    {
      title: "",
      key: "actions",
      width: 92,
      fixed: "right",
      render: (_value, record) => (
        <RoleGuard minimumRole="reviewer">
          <Space size={0}>
            <Button
              type="text"
              size="small"
              icon={<EditOutlined />}
              aria-label={`Edit ${record.qid}`}
              onClick={() => {
                setEditing(record);
                setIsFormOpen(true);
              }}
            />
            <Popconfirm
              title={`Delete ${record.qid}?`}
              description="Every reported metric is computed over this set, so removing a label changes the numbers. It cannot be undone."
              okText="Delete"
              okButtonProps={{ danger: true }}
              cancelText="Keep"
              onConfirm={() => handleDelete(record.qid)}
            >
              <Button
                type="text"
                size="small"
                danger
                icon={<DeleteOutlined />}
                aria-label={`Delete ${record.qid}`}
                loading={
                  deleteMutation.isPending &&
                  deleteMutation.variables === record.qid
                }
              />
            </Popconfirm>
          </Space>
        </RoleGuard>
      ),
    },
  ];

  const categoryOptions = Object.keys(summary?.by_category ?? {}).map(
    (category) => ({ value: category, label: category })
  );

  return (
    <div>
      <PageHeader
        title="Golden set"
        description={
          <>
            Hand-labelled questions with their ground-truth passages. This is
            the most valuable artefact in the repository and the least glamorous
            — every metric reported anywhere depends on these labels being
            right.
          </>
        }
        actions={
          <RoleGuard minimumRole="reviewer">
            <Space size={8} wrap>
              <Tooltip title="Import from data/golden/questions.jsonl — the version-controlled copy.">
                <Button
                  icon={<CloudUploadOutlined />}
                  loading={syncMutation.isPending}
                  onClick={() => handleSync("file_to_db")}
                >
                  Import JSONL
                </Button>
              </Tooltip>
              <Tooltip title="Write the database copy back to JSONL, so label edits are reviewable in a pull request.">
                <Button
                  icon={<CloudDownloadOutlined />}
                  loading={syncMutation.isPending}
                  onClick={() => handleSync("db_to_file")}
                >
                  Export JSONL
                </Button>
              </Tooltip>
              <Button
                type="primary"
                icon={<PlusOutlined />}
                onClick={() => {
                  setEditing(null);
                  setIsFormOpen(true);
                }}
              >
                Add question
              </Button>
            </Space>
          </RoleGuard>
        }
      />

      {validation ? (
        validation.is_valid ? (
          <Alert
            type="success"
            showIcon
            icon={<CheckCircleOutlined />}
            className="mb-4"
            message="Every label resolves against the live index"
            description={`${validation.total_questions} questions · ${validation.answerable} answerable · ${validation.unanswerable} abstention tests (${formatPercent(validation.unanswerable_ratio, 0)})`}
          />
        ) : (
          <Alert
            type="error"
            showIcon
            icon={<WarningOutlined />}
            className="mb-4"
            message={`${validation.missing_chunk_refs} chunk reference(s) do not resolve — retrieval metrics are UNDERSTATED`}
            description={
              <div className="space-y-2">
                <Paragraph className="!mb-0">
                  The usual cause is a chunking-strategy change: chunk ids are
                  strategy-specific, so labels written for one strategy do not
                  resolve under another. Re-ingest with the original strategy,
                  or re-point the labels.
                </Paragraph>
                {validation.issues.slice(0, 6).map((issue) => (
                  <div key={issue.qid} className="text-xs">
                    <span className="font-mono">{issue.qid}</span>:{" "}
                    {issue.problem ||
                      `missing ${issue.missing_chunk_ids.join(", ")}`}
                  </div>
                ))}
              </div>
            }
          />
        )
      ) : null}

      {validation?.warnings?.length > 0 ? (
        <Alert
          type="warning"
          showIcon
          className="mb-4"
          message="Dataset quality notes"
          description={
            <ul className="ml-4 list-disc space-y-1 text-sm">
              {validation.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          }
        />
      ) : null}

      <Row gutter={[16, 16]} className="mb-4">
        <Col xs={12} md={6}>
          <Card size="small" className="shadow-soft">
            <Statistic title="Questions" value={summary?.total ?? 0} />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="shadow-soft">
            <Statistic title="Answerable" value={summary?.answerable ?? 0} />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="shadow-soft">
            <Tooltip title="Questions the corpus deliberately cannot answer. Without these, the abstention rate is unmeasured and a system that always answers scores identically to one that knows when to stop.">
              <div>
                <Statistic
                  title="Abstention tests"
                  value={summary?.unanswerable ?? 0}
                  valueStyle={{ color: env.status.warning }}
                  suffix={
                    summary?.total
                      ? `(${Math.round((summary.unanswerable / summary.total) * 100)}%)`
                      : ""
                  }
                />
              </div>
            </Tooltip>
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="shadow-soft">
            <Tooltip title="Questions whose answer spans more than one passage. A set of single-chunk questions over-reports recall, because real answers are rarely in one place.">
              <div>
                <Statistic
                  title="Multi-chunk answers"
                  value={summary?.multi_chunk ?? 0}
                />
              </div>
            </Tooltip>
          </Card>
        </Col>
      </Row>

      <Card
        className="shadow-soft"
        title="Labelled questions"
        extra={
          <Select
            aria-label="Filter questions by category"
            allowClear
            placeholder="All categories"
            style={{ width: 180 }}
            options={categoryOptions}
            value={filters.category}
            onChange={(category) =>
              setFilters((previous) => ({ ...previous, page: 1, category }))
            }
          />
        }
      >
        <Table
          size="small"
          rowKey="qid"
          loading={questionsQuery.isPending}
          dataSource={questionsQuery.data?.items ?? []}
          columns={columns}
          scroll={{ x: 1180 }}
          pagination={{
            current: filters.page,
            pageSize: filters.pageSize,
            total: questionsQuery.data?.meta?.total ?? 0,
            showSizeChanger: true,
            onChange: (page, pageSize) =>
              setFilters((previous) => ({ ...previous, page, pageSize })),
          }}
        />
      </Card>

      <Modal
        open={isFormOpen}
        title={editing ? `Edit ${editing.qid}` : "Add a golden question"}
        onCancel={() => {
          setIsFormOpen(false);
          setEditing(null);
        }}
        footer={null}
        width={720}
        destroyOnClose
      >
        <GoldenQuestionForm
          initialValues={editing}
          isSaving={createMutation.isPending || updateMutation.isPending}
          onSubmit={handleSave}
        />
      </Modal>
    </div>
  );
}

export default GoldenSetPage;
