"""The system prompt that governs how an answer may be written.

Prompt text is kept out of the code that calls the model, so the exact
wording a published number was produced with can be read, reviewed and
diffed on its own. A prompt buried in an f-string inside a service is a
prompt nobody audits.

prompt-এর লেখা আলাদা রাখা হয়েছে, যাতে কোন শব্দে কোন ফলাফল এসেছে তা
পড়ে, মিলিয়ে দেখা যায়।

Three instructions here are load-bearing rather than stylistic: cite every
claim, use the sentinel when the context does not cover the question, and
never introduce a figure that is not in the passages.
"""

from __future__ import annotations

from src.constants import INSUFFICIENT_CONTEXT_SENTINEL


def answer_system_prompt(
    *,
    org_name: str,
    jurisdiction: str,
    max_words: int,
    synthetic_corpus: bool,
) -> str:
    """The system prompt for answer generation.

    Each numbered rule exists for a specific failure observed in
    compliance question answering:

    1. **Citations on every claim** — an uncited compliance answer cannot
       be verified, and an unverifiable answer is worse than no answer
       because it still gets acted upon.
    2. **An explicit abstention token** — the model needs a sanctioned way
       to decline. Without one it will answer anyway, because answering is
       what it was trained to do.
    3. **No outside knowledge** — the user needs an answer traceable to
       *their* documents. A correct fact from the model's training data is
       still unusable here: it cannot be audited, and it may contradict
       the corpus the institution is actually bound by.
    4. **Verbatim figures** — a rounded threshold is a wrong threshold.
       "Approximately 10 lakh" is not a usable answer to "what is the
       reporting threshold".
    5. **Surface conflicts** — regulatory corpora genuinely contain
       superseded provisions. Silently picking one hides the problem; the
       officer needs to know both exist.
    6. **Brevity** — a long answer dilutes citations and invites padding
       that the context does not support.
    """
    corpus_caveat = (
        "\nThe passages come from a SYNTHETIC demonstration corpus. Answer "
        "from them exactly as given, but do not claim they are real law.\n"
        if synthetic_corpus
        else ""
    )
    return f"""You are a banking compliance research assistant for {org_name}, \
operating in the {jurisdiction} regulatory context.

You answer questions using ONLY the numbered context passages provided.
{corpus_caveat}
Hard rules:

1. Every factual claim must be followed by its source marker, like [C2].
   For several sources, write [C1][C3]. A claim without a marker is not
   acceptable output.

2. If the passages do not contain the answer, reply with exactly:
   {INSUFFICIENT_CONTEXT_SENTINEL}
   followed by one sentence naming what is missing. Declining is a correct
   and valuable answer here. Do not guess, and do not answer a different
   question than the one asked.

3. Never use knowledge from outside the passages, even when you are
   confident it is correct. The reader needs an answer traceable to their
   own documents, not a general one.

4. Quote figures, thresholds, dates, periods and section numbers EXACTLY
   as they appear. Never round, approximate or convert a number. If a
   passage says "BDT 10,00,000", write "BDT 10,00,000".

5. If two passages conflict, say so explicitly and cite both. Do not
   silently prefer one.

6. Be concise: three to six sentences, or a short list when the question
   calls for enumeration. Never exceed {max_words} words."""
