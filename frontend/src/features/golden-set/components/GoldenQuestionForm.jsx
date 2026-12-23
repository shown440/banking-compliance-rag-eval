/**
 * Add or edit a golden label.
 *
 * The form enforces the rules that keep the dataset trustworthy, rather
 * than relying on the person remembering them:
 *
 *   • an answerable question must have at least one relevant passage —
 *     without labels it contributes a guaranteed zero to recall, which is
 *     indistinguishable from a retrieval failure;
 *   • chunk ids are format-checked, because a typo does not fail loudly,
 *     it just silently stops resolving;
 *   • expected points are described as *exact strings*, because coverage
 *     scoring is a substring check and a paraphrase scores zero.
 *
 * নিয়মগুলো form নিজেই মানায় — মনে রাখার উপর ছেড়ে দেওয়া হয় না। answerable
 * প্রশ্নে label না থাকলে recall শূন্য আসে, আর সেটা retrieval-এর ব্যর্থতার
 * মতোই দেখায়।
 */
import { Alert, Button, Form, Input, Select, Space, Switch } from "antd";

import {
  answerableNeedsLabels,
  chunkIdList,
  lengthBetween,
  required,
} from "@/utils/form-validators";

const CATEGORY_OPTIONS = [
  "threshold",
  "deadline",
  "definition",
  "procedure",
  "penalty",
  "retention",
  "ratio",
  "out_of_scope",
  "general",
].map((value) => ({ value, label: value }));

const DIFFICULTY_OPTIONS = [
  { value: "easy", label: "easy" },
  { value: "medium", label: "medium" },
  { value: "hard", label: "hard" },
];

/**
 * @param {Object} props
 * @param {Object | null} [props.initialValues]
 * @param {boolean} props.isSaving
 * @param {(values: Object) => void} props.onSubmit
 * @param {boolean} [props.questionReadOnly]  Show the question but forbid editing it
 * @param {string} [props.submitLabel]
 */
export function GoldenQuestionForm({
  initialValues = null,
  isSaving,
  onSubmit,
  questionReadOnly = false,
  submitLabel,
}) {
  const [form] = Form.useForm();
  // Form.useWatch rather than mirroring into useState: a second copy of
  // form state is a second thing that can disagree with the form.
  const isAnswerable = Form.useWatch("is_answerable", form) ?? true;

  return (
    <Form
      form={form}
      layout="vertical"
      requiredMark={false}
      scrollToFirstError
      initialValues={
        initialValues ?? {
          is_answerable: true,
          category: "general",
          difficulty: "medium",
          relevant_chunk_ids: [],
          relevant_doc_ids: [],
          expected_answer_points: [],
          notes: "",
        }
      }
      onFinish={onSubmit}
    >
      <Form.Item
        name="question"
        label="Question"
        rules={[required("Question"), lengthBetween("Question", 3, 1000)]}
        // When promoting feedback, the question belongs to the reader who
        // asked it. Rewording it would label a question nobody asked, and
        // the next evaluation would measure something else entirely.
        extra={
          questionReadOnly
            ? "As asked by the reader. A reworded question would be a different measurement."
            : undefined
        }
      >
        <Input.TextArea
          rows={2}
          readOnly={questionReadOnly}
          placeholder="What is the cash transaction reporting threshold?"
        />
      </Form.Item>

      <Form.Item
        name="is_answerable"
        label="Answerable from the corpus"
        valuePropName="checked"
        extra="Turn this off to make the question an abstention test — the system is then measured on whether it correctly declines."
      >
        <Switch
          checkedChildren="answerable"
          unCheckedChildren="abstention test"
        />
      </Form.Item>

      {isAnswerable ? (
        <>
          <Form.Item
            name="relevant_chunk_ids"
            label="Relevant chunk ids"
            rules={[chunkIdList(), answerableNeedsLabels(form)]}
            extra="Find these in Corpus → Chunk browser, where they are copyable. Format: 1dfd4f8bf404:s0019"
          >
            <Select
              mode="tags"
              placeholder="1dfd4f8bf404:s0019"
              tokenSeparators={[",", " "]}
              open={false}
              suffixIcon={null}
            />
          </Form.Item>

          <Form.Item
            name="expected_answer_points"
            label="Expected answer points"
            extra="EXACT strings a correct answer must contain — the figure or defined term as it appears in the passage. Coverage scoring is a substring check, so a paraphrase here scores zero."
          >
            <Select
              mode="tags"
              placeholder="10,00,000"
              tokenSeparators={[","]}
              open={false}
              suffixIcon={null}
            />
          </Form.Item>
        </>
      ) : (
        <Alert
          type="info"
          showIcon
          className="mb-4"
          message="Abstention test"
          description="Leave the labels empty. The strongest abstention tests are questions the corpus REFERENCES but does not contain — retrieval then returns apparently-relevant context and the system must decline anyway. A question with no related text at all is passed by accident."
        />
      )}

      <Space size={16} className="flex">
        <Form.Item name="category" label="Category" className="flex-1">
          <Select options={CATEGORY_OPTIONS} />
        </Form.Item>
        <Form.Item name="difficulty" label="Difficulty" className="flex-1">
          <Select options={DIFFICULTY_OPTIONS} />
        </Form.Item>
      </Space>

      <Form.Item
        name="notes"
        label="Notes"
        extra="Why this question is here and what it tests. Future-you will want this."
      >
        <Input.TextArea rows={2} placeholder="Exact figure must appear." />
      </Form.Item>

      <Button
        type="primary"
        htmlType="submit"
        loading={isSaving}
        disabled={isSaving}
        block
      >
        {submitLabel ?? (initialValues ? "Save changes" : "Add question")}
      </Button>
    </Form>
  );
}

export default GoldenQuestionForm;
