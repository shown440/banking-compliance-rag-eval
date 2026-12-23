/**
 * Sign-in screen.
 *
 * Doubles as the project's front door: a reviewer who opens the deployed
 * URL lands here, so it states what the system is, that the corpus is
 * synthetic, and — because this is a public portfolio demo — the
 * credentials to get in.
 *
 * Those credentials come from the backend's `.env` demo block and exist
 * only when `APP_ENV` is not production; the seeder refuses to create
 * them otherwise.
 *
 * এই পাতাটাই প্রজেক্টের সদর দরজা — তাই এখানেই লেখা আছে সিস্টেমটা কী,
 * corpus বানানো, আর ঢোকার credential। ওই অ্যাকাউন্টগুলো production-এ
 * তৈরিই হয় না।
 */
import { LockOutlined, MailOutlined } from "@ant-design/icons";
import {
  Alert,
  Button,
  Card,
  Divider,
  Form,
  Input,
  Space,
  Tag,
  Typography,
  message,
} from "antd";
import { useState } from "react";

import { useAuth } from "@/app/providers/AuthProvider";
import { useBranding } from "@/features/auth/services/auth-services";
import { ApiError } from "@/lib/api-client";
import { env } from "@/shared/config/environment";
import { email, required } from "@/utils/form-validators";

const { Title, Paragraph, Text } = Typography;

/** Demo accounts, matching the backend's seeder. */
const DEMO_ACCOUNTS = [
  {
    email: "admin@example.com",
    role: "admin",
    can: "everything, incl. ablations and the audit trail",
  },
  {
    email: "reviewer@example.com",
    role: "reviewer",
    can: "edit golden labels, run full evaluation",
  },
  {
    email: "analyst@example.com",
    role: "analyst",
    can: "ingest the corpus, run retrieval evaluation",
  },
  {
    email: "viewer@example.com",
    role: "viewer",
    can: "ask questions, read answers",
  },
];
const DEMO_PASSWORD = "ChangeMe#2026";

export function LoginPage() {
  const [form] = Form.useForm();
  const { login } = useAuth();
  const { data: branding } = useBranding();
  const [isSubmitting, setIsSubmitting] = useState(false);

  const appName = branding?.app_long_name ?? env.brand.appLongName;
  const tagline = branding?.tagline ?? env.brand.tagline;

  /**
   * @param {{ email: string, password: string }} values
   */
  const handleSubmit = async (values) => {
    setIsSubmitting(true);
    try {
      const user = await login(values.email, values.password);
      message.success(`Signed in as ${user.full_name}`);
    } catch (error) {
      if (error instanceof ApiError && error.fieldErrors) {
        // Map backend field errors onto the form, so they appear under
        // the input that caused them rather than in a detached banner.
        form.setFields(
          Object.entries(error.fieldErrors).map(([name, errors]) => ({
            name,
            errors,
          }))
        );
      } else {
        message.error(
          error instanceof ApiError ? error.message : "Sign-in failed."
        );
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  /**
   * Fill the form with a demo account.
   *
   * Fills rather than submits, so a reader sees what is being sent before
   * it is sent.
   *
   * @param {string} demoEmail
   */
  const fillDemo = (demoEmail) => {
    form.setFieldsValue({ email: demoEmail, password: DEMO_PASSWORD });
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-soft px-4 py-10">
      <div className="w-full max-w-5xl">
        <div className="grid gap-8 lg:grid-cols-2 lg:items-center">
          {/* ── Explanation ── */}
          <section className="order-2 lg:order-1">
            <div className="mb-4 flex items-center gap-3">
              <div
                className="flex size-12 items-center justify-center rounded-brand text-lg font-bold text-white"
                style={{ backgroundColor: env.brand.primary }}
                aria-hidden="true"
              >
                {env.brand.logoGlyph}
              </div>
              <div>
                <Title level={3} className="!mb-0">
                  {env.brand.appName}
                </Title>
                <Text className="text-slate">{tagline}</Text>
              </div>
            </div>

            <Paragraph className="text-slate">
              A banking-compliance retrieval system whose point is the{" "}
              <strong>evaluation harness</strong>. Hybrid retrieval — lexical
              BM25 plus dense vectors, fused by Reciprocal Rank Fusion — with
              cross-encoder reranking, mandatory citations, and abstention when
              the documents do not support an answer.
            </Paragraph>

            <Paragraph className="text-slate">
              Measured, not asserted: Recall@k, MRR and nDCG against a
              hand-labelled golden set, faithfulness and citation accuracy on
              answers, bootstrap confidence intervals, and a significance-tested
              ablation across retrieval configurations.
            </Paragraph>

            {env.features.showSyntheticBanner ? (
              <Alert
                type="warning"
                showIcon
                className="mb-4"
                message="The corpus is synthetic"
                description="The indexed documents imitate the structure of published regulation, but every threshold, deadline and penalty in them is invented. Nothing here is regulatory guidance."
              />
            ) : null}

            <Space size={12} wrap>
              <a
                href={env.author.repoUrl}
                target="_blank"
                rel="noreferrer noopener"
                className="text-brand hover:underline"
              >
                Source code
              </a>
              <span className="text-slate">·</span>
              <a
                href={env.author.githubUrl}
                target="_blank"
                rel="noreferrer noopener"
                className="text-brand hover:underline"
              >
                {env.author.name}
              </a>
              <span className="text-slate">·</span>
              <a
                href={env.author.linkedinUrl}
                target="_blank"
                rel="noreferrer noopener"
                className="text-brand hover:underline"
              >
                LinkedIn
              </a>
            </Space>
          </section>

          {/* ── Form ── */}
          <section className="order-1 lg:order-2">
            <Card className="shadow-soft">
              <Title level={4} className="!mb-1">
                Sign in
              </Title>
              <Paragraph className="!mb-5 text-slate">{appName}</Paragraph>

              <Form
                form={form}
                layout="vertical"
                onFinish={handleSubmit}
                requiredMark={false}
                scrollToFirstError
                autoComplete="on"
              >
                <Form.Item
                  name="email"
                  label="Email"
                  rules={[required("Email"), email()]}
                >
                  <Input
                    size="large"
                    prefix={<MailOutlined className="text-slate" />}
                    placeholder="analyst@example.com"
                    autoComplete="username"
                  />
                </Form.Item>

                <Form.Item
                  name="password"
                  label="Password"
                  rules={[required("Password")]}
                >
                  <Input.Password
                    size="large"
                    prefix={<LockOutlined className="text-slate" />}
                    placeholder="••••••••"
                    autoComplete="current-password"
                  />
                </Form.Item>

                <Button
                  type="primary"
                  htmlType="submit"
                  size="large"
                  block
                  loading={isSubmitting}
                  disabled={isSubmitting}
                >
                  Sign in
                </Button>
              </Form>

              <Divider plain className="!my-5">
                <Text className="text-xs text-slate">Demo accounts</Text>
              </Divider>

              <div className="space-y-2">
                {DEMO_ACCOUNTS.map((account) => (
                  <button
                    key={account.email}
                    type="button"
                    onClick={() => fillDemo(account.email)}
                    className="flex w-full items-start justify-between gap-3 rounded-brand border border-line px-3 py-2 text-left transition-colors hover:border-brand focus:outline-none focus-visible:ring-2 focus-visible:ring-brand"
                  >
                    <span className="min-w-0">
                      <span className="block truncate font-mono text-xs">
                        {account.email}
                      </span>
                      <span className="block text-xs text-slate">
                        {account.can}
                      </span>
                    </span>
                    <Tag className="m-0 shrink-0 capitalize">
                      {account.role}
                    </Tag>
                  </button>
                ))}
                <Text className="block text-center text-xs text-slate">
                  Password for all: <code>{DEMO_PASSWORD}</code>
                </Text>
              </div>
            </Card>
          </section>
        </div>
      </div>
    </div>
  );
}

export default LoginPage;
