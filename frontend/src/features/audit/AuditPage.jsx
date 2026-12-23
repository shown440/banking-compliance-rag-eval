/**
 * The audit trail, and the chain verifier.
 *
 * `Verify chain` is the control an auditor actually cares about: it
 * recomputes every row's hash from the row before it and names the first
 * broken link.
 *
 * What the page claims, and what it does not: the chain is tamper-
 * EVIDENT, so an alteration is detectable. It is not tamper-PROOF — a
 * party with write access to the database could recompute the whole
 * chain. Overstating an audit guarantee invites reliance the system
 * cannot support, which is worse than having no audit trail, so the
 * limitation is stated on the screen rather than only in a design doc.
 *
 * এটা tamper-evident, tamper-proof নয় — DB-তে write access থাকলে কেউ পুরো
 * chain আবার হিসাব করতে পারে। অডিট নিয়ে বাড়িয়ে বলা, অডিট না থাকার
 * চেয়েও খারাপ। তাই সীমাবদ্ধতাটা স্ক্রিনেই লেখা।
 */
import {
  CheckCircleOutlined,
  SafetyCertificateOutlined,
  WarningOutlined,
} from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Modal,
  Select,
  Space,
  Table,
  Tag,
  Tooltip,
  Typography,
  message,
} from "antd";
import { useState } from "react";

import CopyText from "@/components/CopyText/CopyText";
import PageHeader from "@/components/PageHeader/PageHeader";
import {
  useAuditActions,
  useAuditEvents,
  useVerifyChain,
} from "@/features/audit/services/audit-services";
import { env } from "@/shared/config/environment";
import { formatDateTime, humanise } from "@/utils/format";

const { Paragraph, Text } = Typography;

export function AuditPage() {
  const [filters, setFilters] = useState({
    page: 1,
    pageSize: env.table.pageSize,
    action: undefined,
  });
  const [inspected, setInspected] = useState(null);

  const eventsQuery = useAuditEvents(filters);
  const actionsQuery = useAuditActions();
  const verifyMutation = useVerifyChain();

  const verification = verifyMutation.data;

  const runVerify = () => {
    verifyMutation.mutate(undefined, {
      onSuccess: (data) => {
        if (data.is_intact) {
          message.success(`Chain intact across ${data.rows_checked} rows`);
        } else {
          message.error(
            `Chain BROKEN at index ${data.broken_at_index} (row ${data.broken_at_id})`
          );
        }
      },
      onError: (error) =>
        message.error(error?.message ?? "Verification failed."),
    });
  };

  const columns = [
    {
      title: "#",
      dataIndex: "id",
      key: "id",
      width: 72,
      align: "right",
      render: (id) => <span className="font-mono text-xs">{id}</span>,
    },
    {
      title: "When",
      dataIndex: "occurred_at",
      key: "occurred_at",
      width: 170,
      render: (value) => (
        <span className="text-xs text-slate">{formatDateTime(value)}</span>
      ),
    },
    {
      title: "Action",
      dataIndex: "action",
      key: "action",
      width: 190,
      render: (action) => <Tag className="m-0 text-xs">{humanise(action)}</Tag>,
    },
    {
      title: "Actor",
      key: "actor",
      width: 190,
      render: (_value, record) => (
        <div className="min-w-0">
          <div className="truncate text-xs">{record.actor_email ?? "—"}</div>
          {record.actor_role ? (
            <Tag className="m-0 text-xs capitalize">{record.actor_role}</Tag>
          ) : null}
        </div>
      ),
    },
    {
      title: "Summary",
      dataIndex: "payload",
      key: "summary",
      render: (_value, record) => (
        <button
          type="button"
          onClick={() => setInspected(record)}
          className="text-left text-xs text-slate hover:text-brand focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
        >
          {record.resource_type
            ? `${record.resource_type}${record.resource_id ? `: ${record.resource_id}` : ""}`
            : "view payload"}
        </button>
      ),
    },
    {
      title: (
        <Tooltip title="SHA-256 of this row chained to the one before it. Editing or deleting any earlier row changes every later hash.">
          <span>Row hash</span>
        </Tooltip>
      ),
      dataIndex: "row_hash",
      key: "hash",
      width: 120,
      render: (hash) => (
        <CopyText value={hash} label={`${hash.slice(0, 10)}…`} />
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Audit trail"
        description={
          <>
            Every ingestion, question, label edit and evaluation run, recorded
            append-only with each row hashed to the one before it. Admin only,
            because the trail records who did what.
          </>
        }
        actions={
          <Button
            type="primary"
            icon={<SafetyCertificateOutlined />}
            loading={verifyMutation.isPending}
            onClick={runVerify}
          >
            Verify chain
          </Button>
        }
      />

      {verification ? (
        verification.is_intact ? (
          <Alert
            type="success"
            showIcon
            icon={<CheckCircleOutlined />}
            className="mb-4"
            message={`Chain intact — ${verification.rows_checked} row(s) recomputed and verified`}
            description="Each row's hash matches the hash of the row before it, so no row has been altered or removed since it was written."
          />
        ) : (
          <Alert
            type="error"
            showIcon
            icon={<WarningOutlined />}
            className="mb-4"
            message={`Chain BROKEN at index ${verification.broken_at_index} (row id ${verification.broken_at_id})`}
            description="A row was edited or deleted after it was written. Everything from that point on is no longer verifiable against what was originally recorded."
          />
        )
      ) : null}

      <Alert
        type="info"
        showIcon
        className="mb-4"
        message="What this guarantees, and what it does not"
        description={
          <Paragraph className="!mb-0 text-sm">
            <Text strong>Tamper-evident:</Text> an alteration to history is
            detectable, because every row commits to the entire history before
            it. <Text strong>Not tamper-proof:</Text> a party with write access
            to the database could recompute the whole chain. Making that
            impossible needs an external notary, write-once storage, or periodic
            off-site anchoring of the head hash. Stated plainly because
            overstating an audit guarantee invites reliance the system cannot
            support.
          </Paragraph>
        }
      />

      <Card
        className="shadow-soft"
        title="Events"
        extra={
          <Space size={8}>
            <Select
              aria-label="Filter events by action"
              allowClear
              showSearch
              placeholder="All actions"
              style={{ width: 230 }}
              options={(actionsQuery.data?.actions ?? []).map((action) => ({
                value: action,
                label: humanise(action),
              }))}
              value={filters.action}
              onChange={(action) =>
                setFilters((previous) => ({ ...previous, page: 1, action }))
              }
            />
          </Space>
        }
      >
        <Table
          size="small"
          rowKey="id"
          loading={eventsQuery.isPending}
          dataSource={eventsQuery.data?.items ?? []}
          columns={columns}
          scroll={{ x: 1000 }}
          pagination={{
            current: filters.page,
            pageSize: filters.pageSize,
            total: eventsQuery.data?.meta?.total ?? 0,
            showSizeChanger: true,
            showTotal: (total, range) =>
              `${range[0]}–${range[1]} of ${total} events`,
            onChange: (page, pageSize) =>
              setFilters((previous) => ({ ...previous, page, pageSize })),
          }}
        />
      </Card>

      <Modal
        open={Boolean(inspected)}
        onCancel={() => setInspected(null)}
        footer={null}
        width={720}
        title={inspected ? humanise(inspected.action) : "Event"}
      >
        {inspected ? (
          <div className="space-y-3">
            <div className="text-xs text-slate">
              <div>{formatDateTime(inspected.occurred_at)}</div>
              <div>{inspected.actor_email ?? "system"}</div>
            </div>
            <div>
              <Text strong className="text-xs">
                Payload
              </Text>
              <pre className="mt-1 max-h-72 overflow-auto rounded-brand bg-soft p-3 text-xs">
                {JSON.stringify(inspected.payload, null, 2)}
              </pre>
            </div>
            <div className="space-y-1 text-xs">
              <div>
                <Text className="text-slate">previous hash </Text>
                <span className="font-mono">
                  {inspected.previous_hash ?? "— (genesis row)"}
                </span>
              </div>
              <div>
                <Text className="text-slate">row hash </Text>
                <span className="font-mono">{inspected.row_hash}</span>
              </div>
            </div>
          </div>
        ) : null}
      </Modal>
    </div>
  );
}

export default AuditPage;
