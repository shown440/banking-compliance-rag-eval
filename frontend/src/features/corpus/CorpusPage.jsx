/**
 * Corpus manager: documents, ingestion, and the chunk browser.
 *
 * The chunk browser is the practically important half. Writing a golden
 * label requires an exact `chunk_id`, and a mistyped one does not fail
 * loudly — it silently stops resolving, which shows up later as
 * unexplained recall loss. So ids are copyable here rather than
 * transcribed by hand.
 *
 * golden label-এর জন্য হুবহু chunk_id দরকার। ভুল টাইপ করলে কোনো error আসে
 * না — শুধু পরে recall কমে যায়, আর কারণ বোঝা যায় না। তাই এখান থেকে
 * সরাসরি copy করা যায়।
 */
import {
  DatabaseOutlined,
  DeleteOutlined,
  ReloadOutlined,
  SearchOutlined,
  UploadOutlined,
} from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Col,
  Input,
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
  Upload,
  message,
} from "antd";
import { useState } from "react";

import CopyText from "@/components/CopyText/CopyText";
import PageHeader from "@/components/PageHeader/PageHeader";
import RoleGuard from "@/components/RoleGuard/RoleGuard";
import SyntheticBanner from "@/components/SyntheticBanner/SyntheticBanner";
import {
  useChunk,
  useChunks,
  useDeleteDocument,
  useDocuments,
  useIngestCorpus,
  useUploadDocument,
} from "@/features/corpus/services/corpus-services";
import { useCorpusStats } from "@/features/dashboard/services/dashboard-services";
import { env } from "@/shared/config/environment";
import { flatten, formatCount, formatDateTime, truncate } from "@/utils/format";

const { Paragraph, Text } = Typography;

const STRATEGY_OPTIONS = [
  { value: "section", label: "section — follow numbered provisions" },
  { value: "recursive", label: "recursive — paragraph then sentence" },
  { value: "fixed", label: "fixed — sliding character window" },
];

export function CorpusPage() {
  const { data: stats, refetch: refetchStats } = useCorpusStats();
  const [chunkFilters, setChunkFilters] = useState({
    page: 1,
    pageSize: env.table.pageSize,
    search: undefined,
    docId: undefined,
    strategy: undefined,
  });
  const [searchDraft, setSearchDraft] = useState("");
  const [inspectedChunkId, setInspectedChunkId] = useState(null);

  const documentsQuery = useDocuments({ page: 1, pageSize: 50 });
  const chunksQuery = useChunks(chunkFilters);
  const inspectedChunk = useChunk(inspectedChunkId);
  const ingestMutation = useIngestCorpus();
  const uploadMutation = useUploadDocument();
  const deleteMutation = useDeleteDocument();

  const [ingestStrategy, setIngestStrategy] = useState(undefined);

  /** @param {boolean} reset */
  /**
   * Hand antd's Upload the file and take over from there.
   *
   * `customRequest` rather than antd's built-in `action` URL: the built-in
   * uploader does not carry the access token, does not go through the
   * error envelope, and would report "success" on a 400. Routing it
   * through the same client as every other call keeps one error path.
   *
   * antd-র নিজের uploader token পাঠায় না আর 400-কেও success দেখায় — তাই
   * একই api-client দিয়েই পাঠানো হয়, একটাই error পথ থাকে।
   *
   * @param {{ file: File, onSuccess: Function, onError: Function, onProgress: Function }} options
   */
  const handleUpload = ({ file, onSuccess, onError, onProgress }) => {
    uploadMutation.mutate(
      { file, onProgress: (percent) => onProgress({ percent }) },
      {
        onSuccess: (data) => {
          onSuccess(data);
          message.success(
            `${data.filename} indexed — ${data.stats.chunks_created} chunk(s).`
          );
        },
        onError: (error) => {
          onError(error);
          message.error(error?.message ?? "Upload failed.");
        },
      }
    );
  };

  const runIngest = (reset) => {
    ingestMutation.mutate(
      { reset, strategy: ingestStrategy ?? null },
      {
        onSuccess: (data) => {
          const { stats: ingestStats } = data;
          const reused =
            ingestStats.chunks_reused_from_cache > 0
              ? ` (${ingestStats.chunks_reused_from_cache} embeddings reused from cache)`
              : "";
          message.success(
            `Indexed ${ingestStats.documents_loaded} document(s) into ${ingestStats.chunks_created} chunks${reused}`
          );
          void refetchStats();
        },
        onError: (error) => {
          message.error(error?.message ?? "Ingestion failed.");
        },
      }
    );
  };

  const documentColumns = [
    {
      title: "Document",
      key: "title",
      render: (_value, record) => (
        <div>
          <Text strong className="text-sm">
            {record.title}
          </Text>
          <div className="text-xs text-slate">{record.source_filename}</div>
        </div>
      ),
    },
    {
      title: "Format",
      dataIndex: "doc_format",
      key: "format",
      width: 86,
      render: (format) => <Tag className="m-0 uppercase">{format}</Tag>,
    },
    {
      title: "Chunks",
      dataIndex: "chunk_count",
      key: "chunks",
      width: 90,
      align: "right",
      render: (count) => <span className="font-mono">{count}</span>,
    },
    {
      title: "Characters",
      dataIndex: "char_count",
      key: "chars",
      width: 110,
      align: "right",
      render: (count) => (
        <span className="font-mono text-xs">{formatCount(count)}</span>
      ),
    },
    {
      title: (
        <Tooltip title="Content hash of the normalised body. Re-ingesting an unchanged document is detected here and skipped.">
          <span>Hash</span>
        </Tooltip>
      ),
      dataIndex: "content_sha256",
      key: "hash",
      width: 110,
      render: (hash) => (
        <CopyText value={hash} label={`${hash.slice(0, 8)}…`} />
      ),
    },
    {
      title: "Indexed",
      dataIndex: "ingested_at",
      key: "ingested",
      width: 160,
      render: (value) => (
        <span className="text-xs text-slate">{formatDateTime(value)}</span>
      ),
    },
    {
      title: "",
      key: "actions",
      width: 56,
      render: (_value, record) => (
        <RoleGuard minimumRole="analyst">
          <Popconfirm
            title="Delete this document?"
            description="Its chunks are removed too, and any golden label pointing into it will stop resolving. Run golden validation afterwards."
            okText="Delete"
            okButtonProps={{ danger: true }}
            onConfirm={() =>
              deleteMutation.mutate(record.doc_id, {
                onSuccess: () => {
                  message.success(`Deleted ${record.title}`);
                  void refetchStats();
                },
                onError: (error) =>
                  message.error(error?.message ?? "Delete failed."),
              })
            }
          >
            <Button
              type="text"
              danger
              size="small"
              icon={<DeleteOutlined />}
              aria-label={`Delete ${record.title}`}
            />
          </Popconfirm>
        </RoleGuard>
      ),
    },
  ];

  const chunkColumns = [
    {
      title: "Chunk id",
      dataIndex: "chunk_id",
      key: "chunk_id",
      width: 190,
      render: (chunkId) => <CopyText value={chunkId} />,
    },
    {
      title: "§",
      dataIndex: "section",
      key: "section",
      width: 80,
      render: (section) =>
        section ? (
          <Tag className="m-0 text-xs">§{section}</Tag>
        ) : (
          <span className="text-xs text-slate">—</span>
        ),
    },
    {
      title: "Document",
      dataIndex: "doc_title",
      key: "doc_title",
      width: 190,
      ellipsis: true,
      render: (title) => <span className="text-xs">{title}</span>,
    },
    {
      title: "Preview",
      dataIndex: "preview",
      key: "preview",
      render: (preview, record) => (
        <button
          type="button"
          onClick={() => setInspectedChunkId(record.chunk_id)}
          className="text-left text-xs text-slate hover:text-brand focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        >
          {truncate(flatten(preview), 180)}
        </button>
      ),
    },
    {
      title: "Chars",
      dataIndex: "char_count",
      key: "chars",
      width: 72,
      align: "right",
      render: (count) => <span className="font-mono text-xs">{count}</span>,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Corpus"
        description={
          <>
            Documents, their chunks, and ingestion. Use the chunk browser to
            find the exact ids a golden label needs — ids are copyable here
            because a mistyped one fails silently rather than loudly.
          </>
        }
        actions={
          <RoleGuard minimumRole="analyst">
            <Space size={8} wrap>
              <Select
                aria-label="Chunking strategy"
                placeholder="Chunking strategy"
                options={STRATEGY_OPTIONS}
                value={ingestStrategy}
                onChange={setIngestStrategy}
                allowClear
                style={{ minWidth: 240 }}
              />
              <Button
                icon={<ReloadOutlined />}
                loading={ingestMutation.isPending}
                onClick={() => runIngest(false)}
              >
                Ingest (incremental)
              </Button>
              <Upload
                accept=".md,.txt,.pdf"
                maxCount={1}
                showUploadList={false}
                customRequest={handleUpload}
                disabled={uploadMutation.isPending}
              >
                <Tooltip title="Adds one .md, .txt or .pdf document to the corpus directory and indexes it in the same request. The file is validated before anything is written — type, name, size and content.">
                  <Button
                    icon={<UploadOutlined />}
                    loading={uploadMutation.isPending}
                  >
                    Upload a document
                  </Button>
                </Tooltip>
              </Upload>
              <Popconfirm
                title="Clear the index and re-ingest?"
                description="Every chunk for the active strategy is deleted and rebuilt. Golden labels keep resolving as long as the strategy is unchanged."
                okText="Reset and ingest"
                okButtonProps={{ danger: true }}
                onConfirm={() => runIngest(true)}
              >
                <Button
                  danger
                  icon={<DatabaseOutlined />}
                  loading={ingestMutation.isPending}
                >
                  Reset and ingest
                </Button>
              </Popconfirm>
            </Space>
          </RoleGuard>
        }
      />

      {stats?.synthetic_documents > 0 ? (
        <div className="mb-4">
          <SyntheticBanner allSynthetic={stats.all_documents_synthetic} />
        </div>
      ) : null}

      {uploadMutation.data?.warning ? (
        <Alert
          type="warning"
          showIcon
          closable
          className="mb-4"
          message="The corpus is no longer entirely synthetic"
          description={uploadMutation.data.warning}
        />
      ) : null}

      {ingestMutation.data?.stats?.warnings?.length > 0 ? (
        <Alert
          type="info"
          showIcon
          className="mb-4"
          message="Ingestion notes"
          description={
            <ul className="ml-4 list-disc">
              {ingestMutation.data.stats.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          }
        />
      ) : null}

      <Row gutter={[16, 16]} className="mb-4">
        <Col xs={12} md={6}>
          <Card size="small" className="shadow-soft">
            <Statistic title="Documents" value={stats?.documents ?? 0} />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="shadow-soft">
            <Statistic
              title={`Chunks (${stats?.active_strategy ?? "—"})`}
              value={stats?.active_chunks ?? 0}
              valueStyle={{ color: env.brand.primary }}
            />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="shadow-soft">
            <Statistic
              title="Characters"
              value={formatCount(stats?.total_characters ?? 0)}
            />
          </Card>
        </Col>
        <Col xs={12} md={6}>
          <Card size="small" className="shadow-soft">
            <Statistic
              title="Embedding dimensions"
              value={stats?.embedding_dim ?? 0}
            />
            <Text className="text-xs text-slate">
              {stats?.embedding_model?.split("/").pop() ?? "—"}
            </Text>
          </Card>
        </Col>
      </Row>

      {stats?.chunks_by_strategy &&
      Object.keys(stats.chunks_by_strategy).length > 1 ? (
        <Alert
          type="info"
          showIcon
          className="mb-4"
          message="Several chunking strategies are indexed"
          description={
            <span>
              {Object.entries(stats.chunks_by_strategy)
                .map(([strategy, count]) => `${strategy}: ${count} chunks`)
                .join(" · ")}
              . Chunk ids are strategy-specific, so a golden label written for
              one strategy will not resolve under another. The active strategy
              is <code>{stats.active_strategy}</code>.
            </span>
          }
        />
      ) : null}

      <Card className="mb-4 shadow-soft" title="Documents">
        <Table
          size="small"
          rowKey="doc_id"
          loading={documentsQuery.isPending}
          dataSource={documentsQuery.data?.items ?? []}
          columns={documentColumns}
          pagination={false}
          scroll={{ x: true }}
        />
      </Card>

      <Card
        className="shadow-soft"
        title="Chunk browser"
        extra={
          <Space size={8}>
            <Input
              allowClear
              placeholder="Search text…"
              prefix={<SearchOutlined className="text-slate" />}
              value={searchDraft}
              onChange={(event) => setSearchDraft(event.target.value)}
              onPressEnter={() =>
                setChunkFilters((previous) => ({
                  ...previous,
                  page: 1,
                  search: searchDraft || undefined,
                }))
              }
              style={{ width: 220 }}
            />
            <Select
              aria-label="Filter chunks by document"
              allowClear
              placeholder="All documents"
              style={{ width: 200 }}
              options={(documentsQuery.data?.items ?? []).map((document) => ({
                value: document.doc_id,
                label: document.title,
              }))}
              value={chunkFilters.docId}
              onChange={(docId) =>
                setChunkFilters((previous) => ({ ...previous, page: 1, docId }))
              }
            />
          </Space>
        }
      >
        <Table
          size="small"
          rowKey="chunk_id"
          loading={chunksQuery.isPending}
          dataSource={chunksQuery.data?.items ?? []}
          columns={chunkColumns}
          scroll={{ x: true }}
          // antd's virtual mode above the configured threshold, so a large
          // corpus does not render thousands of DOM rows.
          virtual={
            (chunksQuery.data?.meta?.total ?? 0) > env.table.virtualThreshold
          }
          pagination={{
            current: chunkFilters.page,
            pageSize: chunkFilters.pageSize,
            total: chunksQuery.data?.meta?.total ?? 0,
            showSizeChanger: true,
            showTotal: (total, range) =>
              `${range[0]}–${range[1]} of ${formatCount(total)} chunks`,
            onChange: (page, pageSize) =>
              setChunkFilters((previous) => ({ ...previous, page, pageSize })),
          }}
        />
      </Card>

      <Modal
        open={Boolean(inspectedChunkId)}
        onCancel={() => setInspectedChunkId(null)}
        footer={null}
        width={760}
        title={
          inspectedChunk.data ? (
            <Space size={8} wrap>
              <Text strong>{inspectedChunk.data.doc_title}</Text>
              {inspectedChunk.data.section ? (
                <Tag className="m-0">§{inspectedChunk.data.section}</Tag>
              ) : null}
              <CopyText value={inspectedChunk.data.chunk_id} />
            </Space>
          ) : (
            "Chunk"
          )
        }
      >
        {inspectedChunk.isPending ? (
          <Paragraph className="text-slate">Loading…</Paragraph>
        ) : (
          <Paragraph className="passage-text max-h-[60vh] overflow-auto rounded-brand bg-soft p-4 text-sm">
            {inspectedChunk.data?.preview}
          </Paragraph>
        )}
      </Modal>
    </div>
  );
}

export default CorpusPage;
