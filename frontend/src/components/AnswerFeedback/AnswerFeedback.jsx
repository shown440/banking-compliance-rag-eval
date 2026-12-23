/**
 * The control that turns a reader's reaction into evaluation data.
 *
 * Three verdicts, not two. "Helpful / wrong / incomplete" separates the
 * two failures that need different fixes: a wrong answer is a generation
 * or grounding defect, an incomplete one is almost always a retrieval
 * defect — the passage holding the second half of the answer was never
 * in the candidate pool. Collapsing both into a thumbs-down would throw
 * away the part that says where to look.
 *
 * তিনটা verdict, দুইটা নয় — "ভুল" মানে generation/grounding সমস্যা, আর
 * "অসম্পূর্ণ" মানে প্রায় সবসময়ই retrieval সমস্যা। দুটোকে এক thumbs-down
 * বানালে কোথায় খুঁজতে হবে সেই তথ্যটাই হারিয়ে যেত।
 *
 * What is submitted is what the reader saw: the answer text, the passages
 * it was given, the citations it made, whether it abstained, and the
 * configuration fingerprint. Without the fingerprint a reviewer cannot
 * tell a live defect from a complaint about a configuration nobody runs.
 */
import {
  DislikeOutlined,
  LikeOutlined,
  MinusCircleOutlined,
} from "@ant-design/icons";
import { Alert, Button, Input, Space, Tooltip, Typography } from "antd";
import { useState } from "react";

import { useSubmitFeedback } from "@/features/feedback/services/feedback-services";

const { Text } = Typography;

/** The verdicts, with what each one tells a reviewer. */
const VERDICTS = [
  {
    value: "helpful",
    label: "Helpful",
    icon: <LikeOutlined />,
    hint: "Correct and complete. Recorded as well, so the queue is not only complaints — a verdict stream of nothing but failures cannot show whether a change helped.",
  },
  {
    value: "wrong",
    label: "Wrong",
    icon: <DislikeOutlined />,
    hint: "Says something the documents do not. A generation or grounding defect, and the most serious one this system can have.",
  },
  {
    value: "incomplete",
    label: "Incomplete",
    icon: <MinusCircleOutlined />,
    hint: "True as far as it goes, but missing part of the answer. Usually means the passage holding the rest was never retrieved.",
  },
];

/**
 * @param {Object} props
 * @param {string} props.question       The question as asked
 * @param {Object} props.answer         The `/ask` answer payload
 * @param {string[]} [props.citedChunkIds]
 */
export function AnswerFeedback({ question, answer, citedChunkIds = [] }) {
  const [verdict, setVerdict] = useState(null);
  const [comment, setComment] = useState("");
  const submitMutation = useSubmitFeedback();

  const submitted = submitMutation.isSuccess;

  /** @param {string} chosen */
  const send = (chosen) => {
    setVerdict(chosen);
    submitMutation.mutate({
      question,
      verdict: chosen,
      answerText: answer?.answer ?? "",
      comment: comment.trim(),
      retrievedChunkIds: (answer?.retrieved ?? []).map(
        (passage) => passage.chunk.chunk_id
      ),
      citedChunkIds,
      abstained: Boolean(answer?.abstained),
      configFingerprint: answer?.config_fingerprint ?? "",
    });
  };

  if (submitted) {
    return (
      <Alert
        type="success"
        showIcon
        className="mt-4"
        message="Recorded for review"
        description={
          <Text className="text-xs">
            A reviewer can turn this into a golden question, which is how the
            evaluation set grows from use. It is not added automatically — an
            unreviewed label is worse than no label, because every published
            metric would then rest on it.
          </Text>
        }
      />
    );
  }

  return (
    <div className="mt-4 border-t border-line pt-4">
      <Text className="mb-2 block text-xs font-medium uppercase tracking-wide text-slate">
        Was this answer right?
      </Text>
      <Space direction="vertical" size={8} className="w-full">
        <Input.TextArea
          aria-label="What was wrong with this answer"
          rows={2}
          value={comment}
          maxLength={2000}
          onChange={(event) => setComment(event.target.value)}
          placeholder="What was wrong with it? (optional, and the most useful field — it is the one thing that cannot be inferred from the answer itself)"
        />
        <Space size={8} wrap>
          {VERDICTS.map((option) => (
            <Tooltip key={option.value} title={option.hint}>
              <Button
                size="small"
                icon={option.icon}
                loading={submitMutation.isPending && verdict === option.value}
                disabled={submitMutation.isPending}
                onClick={() => send(option.value)}
              >
                {option.label}
              </Button>
            </Tooltip>
          ))}
        </Space>
        {submitMutation.isError ? (
          <Alert
            type="error"
            showIcon
            message="Feedback could not be recorded"
            description={submitMutation.error?.message ?? "Unexpected failure."}
          />
        ) : null}
      </Space>
    </div>
  );
}

export default AnswerFeedback;
