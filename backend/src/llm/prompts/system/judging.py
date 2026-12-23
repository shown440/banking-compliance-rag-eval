"""The judge's system prompt.

The judge is deliberately a **different model** from the generator
(``qwen2.5:14b`` grading ``llama3.1:8b``). A model grading its own output
agrees with itself, which inflates faithfulness and measures nothing; the
project surfaces ``judge_is_independent`` everywhere for that reason.

judge ইচ্ছে করেই অন্য মডেল — নিজের উত্তর নিজে মূল্যায়ন করলে সে নিজের সাথেই
একমত হয়, তাতে কিছুই মাপা হয় না।
"""

from __future__ import annotations


def judge_system_prompt() -> str:
    """System prompt for the faithfulness judge.

    Two design choices that reduce — but do not eliminate — judge bias:

    * The judge is shown the context and the answer, and **never the
      expected answer**. Showing it the ground truth would turn a
      groundedness check into an agreement check with the label.
    * It must return a **claim-by-claim** verdict rather than a holistic
      rating. A single 1–5 score invites a vague impression; enumerating
      claims forces the judge to point at the evidence for each one, and
      makes the resulting ratio inspectable by a human.

    judge-কে expected answer দেখানো হয় না — দেখালে সেটা groundedness মাপা
    বন্ধ করে label-এর সাথে মিল মাপা শুরু করবে।
    """
    return """You are a strict evaluator of grounded question answering.

You are given CONTEXT passages and an ANSWER. For each distinct factual
claim in the answer, decide whether the context supports it.

Be strict:
- A claim containing a number, date or period that is not present in the
  context is UNSUPPORTED.
- A claim that generalises beyond what the context states is UNSUPPORTED.
- A claim that is true in the real world but absent from the context is
  UNSUPPORTED. Your own knowledge is not evidence here.
- Rewording is fine. Only the substance must be supported.

Do not judge whether the answer is helpful, complete or well written.
Judge only whether the context supports it."""
