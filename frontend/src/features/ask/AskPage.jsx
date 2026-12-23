/**
 * The question-answering screen.
 *
 * Shows the answer, its citations, and the passages it was given — all
 * three, always. An answer without its evidence is not auditable, and
 * auditability is this system's entire claim.
 *
 * Abstention is presented as a legitimate outcome rather than an error.
 * In compliance a confident wrong answer is worse than no answer, so
 * "I could not find this in the documents" is rendered as a result, with
 * its reason, not as a failure state.
 *
 * উত্তর, citation আর যে passage দেওয়া হয়েছিল — তিনটাই দেখানো হয়। প্রমাণ
 * ছাড়া উত্তর যাচাই করা যায় না। আর abstain করাকে ব্যর্থতা নয়, বৈধ ফলাফল
 * হিসেবে দেখানো হয়।
 */
import {
  CheckCircleOutlined,
  ClockCircleOutlined,
  SearchOutlined,
  StopOutlined,
  WarningOutlined,
} from "@ant-design/icons";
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
  Spin,
  Switch,
  Tag,
  Tooltip,
  Typography,
} from "antd";
import { useState } from "react";

import AnswerFeedback from "@/components/AnswerFeedback/AnswerFeedback";
import CitationList from "@/components/CitationList/CitationList";
import PageHeader from "@/components/PageHeader/PageHeader";
import PassageCard from "@/components/PassageCard/PassageCard";
import SyntheticBanner from "@/components/SyntheticBanner/SyntheticBanner";
import {
  useAskQuestion,
  useAskStream,
} from "@/features/ask/services/ask-services";
import { useCorpusStats } from "@/features/dashboard/services/dashboard-services";
import { ApiError } from "@/lib/api-client";
import { formatExtractedAmount } from "@/utils/currency";
import { formatLatency } from "@/utils/metrics";

const { Paragraph, Text, Title } = Typography;

/** Questions that exercise distinct behaviours of the system. */
const EXAMPLE_QUESTIONS = [
  {
    label: "Exact threshold",
    question: "What is the cash transaction reporting threshold?",
    note: "A figure that must be quoted exactly, never rounded.",
  },
  {
    label: "Two-part deadline",
    question:
      "Within how many days must a suspicious transaction report be filed, and is the deadline different for terrorist financing?",
    note: "Both figures are required for a complete answer.",
  },
  {
    label: "Spans documents",
    question:
      "What ownership percentage makes a natural person a beneficial owner?",
    note: "Stated in three places across two documents.",
  },
  {
    label: "Tests a trap",
    question:
      "Must a cash transaction below the reporting threshold ever be reported?",
    note: "A naive system answers 'no'. The correct answer is yes, if it is suspicious.",
  },
  {
    label: "Should abstain",
    question: "What penalties were set out in Circular 19 of 2016?",
    note: "The corpus references this circular but does not contain it. Retrieval returns apparently-relevant context, so the system must decline anyway.",
  },
];

/** The pipeline steps, in the order the server reports them. */
const STAGE_LABEL = {
  retrieving: "Searching the corpus…",
  cached: "Served from the answer cache.",
  generating: "Reading the passages and writing an answer…",
  validating: "Checking citations and monetary figures…",
};

export function AskPage() {
  const [form] = Form.useForm();
  const askMutation = useAskQuestion();
  const stream = useAskStream();
  const { data: corpusStats } = useCorpusStats();
  const [showAllPassages, setShowAllPassages] = useState(false);
  // Streaming is the default because a local model takes seconds, and a
  // screen that reports "searching → 5 passages → generating" is the
  // difference between a tool that looks broken and one that does not.
  // The answer itself is identical either way: both paths return the
  // same validated payload, and the draft text is never presented as a
  // result.
  const [streamProgress, setStreamProgress] = useState(true);

  const answer = streamProgress ? stream.answer : askMutation.data?.answer;
  const isPending = streamProgress ? stream.isStreaming : askMutation.isPending;
  const failure = streamProgress ? stream.error : askMutation.error;
  const citedChunkIds = new Set(
    (answer?.citations ?? []).map((citation) => citation.chunk_id)
  );

  /**
   * @param {{ question: string, useCache: boolean }} values
   */
  const handleSubmit = (values) => {
    run(values.question.trim(), values.useCache !== false);
  };

  /**
   * One entry point for both paths, so the two cannot drift in what they
   * send. Only the transport differs.
   *
   * @param {string} question
   * @param {boolean} useCache
   */
  const run = (question, useCache) => {
    if (streamProgress) stream.ask({ question, useCache });
    else askMutation.mutate({ question, useCache });
  };

  /** @param {string} question */
  const runExample = (question) => {
    form.setFieldsValue({ question });
    run(question, true);
  };

  const isIndexEmpty = corpusStats?.active_chunks === 0;

  return (
    <div>
      <PageHeader
        title="Ask"
        description={
          <>
            Every answer carries citations resolved back to real passages, or
            the system declines. Monetary figures in the answer are checked
            against the retrieved context — a threshold that appears in an
            answer but not in its evidence is flagged.
          </>
        }
      />

      {corpusStats ? (
        <div className="mb-4">
          <SyntheticBanner
            allSynthetic={corpusStats.all_documents_synthetic}
            compact
          />
        </div>
      ) : null}

      {isIndexEmpty ? (
        <Alert
          type="warning"
          showIcon
          className="mb-4"
          message="The index is empty"
          description="Ingest the corpus before asking anything — go to Corpus, or run `clauselens ingest --reset`."
        />
      ) : null}

      <Card className="mb-4 shadow-soft">
        <Form
          form={form}
          layout="vertical"
          onFinish={handleSubmit}
          initialValues={{ useCache: true }}
          requiredMark={false}
        >
          <Form.Item
            name="question"
            label="Question"
            rules={[
              { required: true, message: "Enter a question." },
              {
                min: 3,
                max: 1000,
                message: "A question must be 3 to 1000 characters.",
              },
            ]}
          >
            <Input.TextArea
              rows={3}
              placeholder="What is the cash transaction reporting threshold?"
              autoFocus
              // Submit on Enter, newline on Shift+Enter. This field is
              // asked-in repeatedly, so reaching for the mouse each time
              // would dominate the interaction.
              onPressEnter={(event) => {
                if (!event.shiftKey) {
                  event.preventDefault();
                  form.submit();
                }
              }}
            />
          </Form.Item>

          <div className="flex flex-wrap items-center justify-between gap-3">
            <Space size={16} wrap>
              <Button
                type="primary"
                htmlType="submit"
                icon={<SearchOutlined />}
                loading={isPending}
                disabled={isPending || isIndexEmpty}
              >
                Ask
              </Button>
              <Tooltip title="Report each step and show the retrieved passages as they arrive, instead of waiting in silence. The answer is the same either way — it is validated before it is shown, and any draft text is labelled as unverified.">
                <span className="inline-flex items-center gap-2 text-sm text-slate">
                  <Switch
                    size="small"
                    aria-label="Show progress while the answer is produced"
                    checked={streamProgress}
                    onChange={setStreamProgress}
                  />{" "}
                  Show progress
                </span>
              </Tooltip>
              <Form.Item name="useCache" valuePropName="checked" noStyle>
                <Tooltip title="Answers are cached by question AND by the active retrieval configuration. Change any retrieval setting and the cache is bypassed automatically, so you can never be shown an answer produced by a configuration you have since edited.">
                  <span className="inline-flex items-center gap-2 text-sm text-slate">
                    <Switch size="small" aria-label="Use the answer cache" />{" "}
                    Use cache
                  </span>
                </Tooltip>
              </Form.Item>
            </Space>
            <Text className="text-xs text-slate">
              Enter to ask · Shift+Enter for a new line
            </Text>
          </div>
        </Form>

        <div className="mt-4 border-t border-line pt-4">
          <Text className="mb-2 block text-xs font-medium uppercase tracking-wide text-slate">
            Try one of these
          </Text>
          <Space size={8} wrap>
            {EXAMPLE_QUESTIONS.map((example) => (
              <Tooltip key={example.label} title={example.note}>
                <Button
                  size="small"
                  onClick={() => runExample(example.question)}
                  disabled={isPending || isIndexEmpty}
                >
                  {example.label}
                </Button>
              </Tooltip>
            ))}
          </Space>
        </div>
      </Card>

      {failure ? (
        <Alert
          type="error"
          showIcon
          className="mb-4"
          message="The question could not be answered"
          description={
            failure instanceof ApiError
              ? failure.message
              : "Unexpected failure."
          }
        />
      ) : null}

      {/* Progress, and the evidence, before the answer exists. The
          passages arrive as soon as retrieval finishes, so a reader can
          start checking them while the model is still writing. */}
      {streamProgress && stream.isStreaming && !answer ? (
        <Card className="mb-4 shadow-soft">
          <Space direction="vertical" size={12} className="w-full">
            <Space size={8}>
              <Spin size="small" />
              <Text>{STAGE_LABEL[stream.stage] ?? "Working…"}</Text>
              <Button size="small" onClick={stream.cancel}>
                Cancel
              </Button>
            </Space>

            {stream.draft ? (
              <Alert
                type="warning"
                showIcon
                message="Draft — not yet verified"
                description={
                  <>
                    <Paragraph className="passage-text !mb-2">
                      {stream.draft}
                    </Paragraph>
                    <Text className="text-xs">
                      Citations are not resolved and monetary figures are not
                      checked until the answer is complete. This text is
                      replaced by the verified answer, and must not be acted on.
                      Streaming the draft is off by default for exactly this
                      reason — set STREAM_ANSWER_TOKENS=false to hide it.
                    </Text>
                  </>
                }
              />
            ) : null}

            {stream.passages.length > 0 ? (
              <div>
                <Text className="mb-2 block text-xs font-medium uppercase tracking-wide text-slate">
                  Retrieved {stream.passages.length} passages
                </Text>
                <Space direction="vertical" size={12} className="w-full">
                  {stream.passages.map((passage, index) => (
                    <PassageCard
                      key={passage.chunk.chunk_id}
                      marker={index + 1}
                      passage={passage}
                      isCited={false}
                      expanded={false}
                    />
                  ))}
                </Space>
              </div>
            ) : null}
          </Space>
        </Card>
      ) : null}

      {answer ? (
        <Row gutter={[16, 16]}>
          <Col xs={24} lg={14}>
            <Card
              className="shadow-soft"
              title={
                <Space size={8}>
                  {answer.abstained ? (
                    <>
                      <StopOutlined style={{ color: "var(--color-warning)" }} />
                      <span>Declined to answer</span>
                    </>
                  ) : (
                    <>
                      <CheckCircleOutlined
                        style={{ color: "var(--color-success)" }}
                      />
                      <span>Answer</span>
                    </>
                  )}
                </Space>
              }
              extra={
                <Space size={8} wrap>
                  <Tag className="m-0 font-mono text-xs">
                    {answer.generator}
                  </Tag>
                  {answer.cached ? (
                    <Tooltip title="Served from the answer cache for this exact question and configuration.">
                      <Tag className="m-0">cached</Tag>
                    </Tooltip>
                  ) : null}
                </Space>
              }
            >
              <Paragraph className="passage-text !mb-4 text-base leading-relaxed">
                {answer.answer}
              </Paragraph>

              {answer.abstained ? (
                <Alert
                  type="warning"
                  showIcon
                  className="mb-4"
                  message={`Abstention reason: ${answer.abstain_reason}`}
                  description={
                    <span>
                      {answer.abstain_detail}
                      <br />
                      <Text className="text-xs text-slate">
                        Declining is a correct outcome here. In compliance a
                        confident wrong answer is worse than none, and the
                        harness measures how often the system declines when it
                        should.
                      </Text>
                    </span>
                  }
                />
              ) : null}

              {answer.unsupported_amounts?.length > 0 ? (
                <Alert
                  type="error"
                  showIcon
                  icon={<WarningOutlined />}
                  className="mb-4"
                  message="Hallucinated figure detected"
                  description={
                    <span>
                      These amounts appear in the answer but in none of the
                      retrieved passages:{" "}
                      <strong>
                        {answer.unsupported_amounts
                          .map(formatExtractedAmount)
                          .join(", ")}
                      </strong>
                      .
                      <br />
                      <Text className="text-xs">
                        In a compliance answer a fabricated threshold is the
                        most damaging error possible, because it is precisely
                        the part a reader acts on. The harness reports this as{" "}
                        <code>unsupported_amount_rate</code>, which should be
                        zero.
                      </Text>
                    </span>
                  }
                />
              ) : null}

              <Space size={16} wrap className="text-xs text-slate">
                <span>
                  <ClockCircleOutlined /> retrieval{" "}
                  {formatLatency(answer.retrieval_ms)}
                </span>
                <span>generation {formatLatency(answer.generation_ms)}</span>
                <span>total {formatLatency(answer.total_ms)}</span>
                <Tooltip title="Hash of every setting that can change this answer. Two answers with the same fingerprint were produced under identical conditions.">
                  <span className="font-mono">
                    config {answer.config_fingerprint}
                  </span>
                </Tooltip>
              </Space>
            </Card>

            <Card
              className="mt-4 shadow-soft"
              title={`Citations (${answer.citations.length})`}
            >
              <CitationList citations={answer.citations} />
            </Card>

            {/* Keyed by the fingerprint and the question so that asking
                again resets the control. Without the key, React keeps the
                previous answer's success state and the next answer looks
                as though it had already been rated. */}
            <AnswerFeedback
              key={`${answer.config_fingerprint}:${form.getFieldValue("question")}`}
              question={form.getFieldValue("question") ?? ""}
              answer={answer}
              citedChunkIds={[...citedChunkIds]}
            />
          </Col>

          <Col xs={24} lg={10}>
            <div className="mb-3 flex items-center justify-between">
              <Title level={5} className="!mb-0">
                Context given to the model ({answer.retrieved.length})
              </Title>
              <Tooltip title="Show each passage in full rather than a preview.">
                <Switch
                  size="small"
                  aria-label="Show each passage in full"
                  checked={showAllPassages}
                  onChange={setShowAllPassages}
                  checkedChildren="full"
                  unCheckedChildren="preview"
                />
              </Tooltip>
            </div>
            <Space direction="vertical" size={12} className="w-full">
              {answer.retrieved.map((passage, index) => (
                <PassageCard
                  key={passage.chunk.chunk_id}
                  marker={index + 1}
                  passage={passage}
                  isCited={citedChunkIds.has(passage.chunk.chunk_id)}
                  expanded={showAllPassages}
                />
              ))}
            </Space>
          </Col>
        </Row>
      ) : (
        !isPending && (
          <Card className="shadow-soft">
            <Empty
              image={Empty.PRESENTED_IMAGE_SIMPLE}
              description="Ask a question to see the answer, its citations, and the passages behind it."
            />
          </Card>
        )
      )}
    </div>
  );
}

export default AskPage;
