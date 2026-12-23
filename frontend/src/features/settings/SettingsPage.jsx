/**
 * The exact active configuration, read-only.
 *
 * Published because "what settings produced this number?" must be
 * answerable without shell access to the server. Read-only on purpose:
 * configuration lives in `backend/.env` and is validated at boot, so a
 * runtime override from a browser would create a state the configuration
 * file does not describe — and then a stored evaluation result would
 * reference conditions nobody can reconstruct.
 *
 * শুধু পড়া যায়, বদলানো যায় না। কনফিগ `.env`-এ থাকে আর boot-এ যাচাই হয়;
 * ব্রাউজার থেকে বদলালে সংরক্ষিত eval ফলাফলের শর্ত আর কেউ মেলাতে পারবে না।
 */
import {
  Card,
  Col,
  Descriptions,
  Row,
  Space,
  Tag,
  Tooltip,
  Typography,
} from "antd";

import PageHeader from "@/components/PageHeader/PageHeader";
import QueryState from "@/components/QueryState/QueryState";
import {
  useConfig,
  useHealth,
} from "@/features/dashboard/services/dashboard-services";
import { env } from "@/shared/config/environment";
import { humanise } from "@/utils/format";

const { Paragraph, Text } = Typography;

/**
 * Render one configuration group.
 *
 * @param {Object} props
 * @param {string} props.title
 * @param {Object} props.values
 * @param {string} [props.note]
 */
function ConfigGroup({ title, values, note }) {
  return (
    <Card size="small" className="h-full shadow-soft" title={title}>
      <Descriptions column={1} size="small" colon={false}>
        {Object.entries(values ?? {}).map(([key, value]) => (
          <Descriptions.Item key={key} label={humanise(key)}>
            <span className="font-mono text-xs">
              {value === null || value === undefined ? "—" : String(value)}
            </span>
          </Descriptions.Item>
        ))}
      </Descriptions>
      {note ? (
        <Text className="mt-2 block text-xs text-slate">{note}</Text>
      ) : null}
    </Card>
  );
}

export function SettingsPage() {
  const configQuery = useConfig();
  const { data: health } = useHealth();

  return (
    <div>
      <PageHeader
        title="Configuration"
        description={
          <>
            The exact settings that produced the current results. Read-only:
            configuration lives in <code>backend/.env</code> and is validated at
            startup, so a stored evaluation result always references conditions
            that can be reconstructed.
          </>
        }
        meta={
          health ? (
            <Space size={8} wrap>
              <Tag className="m-0">{health.app_env}</Tag>
              <Tag className="m-0 font-mono text-xs">v{health.version}</Tag>
              <Tooltip title="Hash of every setting that can change a retrieval result. Stored on each evaluation run, so two runs are comparable only when these match.">
                <Tag className="m-0 font-mono text-xs">
                  {configQuery.data?.fingerprint ?? "—"}
                </Tag>
              </Tooltip>
            </Space>
          ) : null
        }
      />

      <QueryState
        isPending={configQuery.isPending}
        isError={configQuery.isError}
        error={configQuery.error}
        onRetry={configQuery.refetch}
        data={configQuery.data}
      >
        {(config) => (
          <Row gutter={[16, 16]}>
            <Col xs={24} lg={12}>
              <ConfigGroup
                title="Retrieval"
                values={config.retrieval}
                note="Changing any of these invalidates every cached answer automatically, because the answer cache key includes a hash of this block."
              />
            </Col>
            <Col xs={24} lg={12}>
              <ConfigGroup
                title="Models"
                values={config.models}
                note="The judge is configured separately from the generator. A model grading its own output prefers its own phrasing, which inflates faithfulness."
              />
            </Col>
            <Col xs={24} lg={12}>
              <ConfigGroup
                title="Generation, citations and abstention"
                values={config.generation}
                note="The relevance floor is compared against sigmoid-normalised rerank scores only. RRF values live on a different scale entirely, where a 0.25 threshold would abstain on every question."
              />
            </Col>
            <Col xs={24} lg={12}>
              <ConfigGroup
                title="Evaluation harness"
                values={config.evaluation}
                note="The random seed is fixed so published confidence intervals and p-values are reproducible. An interval that moves between runs of the same data is not a result anyone can check."
              />
            </Col>
            <Col xs={24}>
              <Card size="small" className="shadow-soft" title="Branding">
                <Paragraph className="text-sm text-slate">
                  Every name, colour, font and link in this interface comes from
                  the <code>VITE_BRAND_*</code> block in{" "}
                  <code>frontend/.env</code>, and the API&apos;s own identity
                  from the matching block in <code>backend/.env</code>. Nothing
                  is hardcoded, which is why renaming the product is one edit
                  rather than a search-and-replace that misses two places.
                </Paragraph>
                <Descriptions
                  column={{ xs: 1, sm: 2, lg: 3 }}
                  size="small"
                  colon={false}
                >
                  <Descriptions.Item label="Product">
                    {env.brand.appLongName}
                  </Descriptions.Item>
                  <Descriptions.Item label="Institution">
                    {env.brand.orgName}
                  </Descriptions.Item>
                  <Descriptions.Item label="Primary colour">
                    <Space size={6}>
                      <span
                        className="inline-block size-3 rounded"
                        style={{ background: env.brand.primary }}
                        aria-hidden="true"
                      />
                      <span className="font-mono text-xs">
                        {env.brand.primary}
                      </span>
                    </Space>
                  </Descriptions.Item>
                  <Descriptions.Item label="Jurisdiction">
                    {health?.generator ? null : null}
                    {env.locale.currencyCode} · {env.locale.timezone}
                  </Descriptions.Item>
                  <Descriptions.Item label="Author">
                    <a
                      href={env.author.githubUrl}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="text-brand hover:underline"
                    >
                      {env.author.name}
                    </a>
                  </Descriptions.Item>
                  <Descriptions.Item label="Repository">
                    <a
                      href={env.author.repoUrl}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="text-brand hover:underline"
                    >
                      source
                    </a>
                  </Descriptions.Item>
                </Descriptions>
              </Card>
            </Col>
          </Row>
        )}
      </QueryState>
    </div>
  );
}

export default SettingsPage;
