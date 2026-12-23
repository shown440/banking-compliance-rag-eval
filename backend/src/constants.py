"""Named constants.

Anything that would otherwise be a bare number or string inside an
algorithm lives here, with the reason for its value written down. A magic
number in retrieval code is worse than usual: it silently changes a
measured result, and six months later nobody can say whether 0.7 was
chosen by experiment or by accident.

যে সংখ্যা experiment করে পাওয়া, আর যে সংখ্যা অনুমান — দুটোর পার্থক্য
লেখা না থাকলে পরে কেউ বুঝবে না। তাই প্রতিটার কারণ এখানে লেখা।
"""

from __future__ import annotations

# ── Citation markers ──────────────────────────────────────────────────
#: Passages are labelled [C1], [C2]… in the prompt rather than by chunk id.
#: Language models reproduce a two-token marker far more reliably than a
#: 20-character hash, and a mangled citation is indistinguishable from a
#: fabricated one.
CITATION_PREFIX = "C"
CITATION_MARKER_TEMPLATE = "[C{index}]"

#: The exact string the model is instructed to emit when the context does
#: not support an answer. Matched literally, so it must not be translated
#: or reworded without changing the prompt in the same commit.
INSUFFICIENT_CONTEXT_SENTINEL = "INSUFFICIENT_CONTEXT"

# ── Page provenance ───────────────────────────────────────────────────
#: Inserted into the extracted text stream during PDF loading, so that a
#: chunk produced later can still report which page it came from. A
#: sentinel in the text survives arbitrary splitting; metadata does not.
PAGE_MARKER_TEMPLATE = "[[PAGE:{page}]]"

# ── Retrieval ─────────────────────────────────────────────────────────
#: Multiplier applied to the candidate pool before MMR runs. MMR needs
#: more candidates than it returns, or it has nothing to diversify over.
MMR_CANDIDATE_MULTIPLIER = 2

#: Reciprocal Rank Fusion constant from Cormack, Clarke & Buettcher (2009).
#: Kept as the documented default rather than tuned, because tuning it on
#: the same golden set used to report results would overfit the number
#: this project exists to report honestly.
DEFAULT_RRF_K = 60

#: Cross-encoder logits are unbounded (roughly -12…+12 for ms-marco
#: models). Dividing by this before the sigmoid keeps the mapped score
#: from saturating to 0 or 1 across the usable range, which matters
#: because the abstention floor is compared against the mapped value.
RERANK_SIGMOID_SCALE = 4.0

# ── Evaluation ────────────────────────────────────────────────────────
#: Golden-set size band. Below the floor, a single mislabelled question
#: moves a metric by 5 percentage points and conclusions become noise;
#: above the ceiling, hand-verification stops happening and label quality
#: silently rots, which is worse than a small set.
MIN_RECOMMENDED_GOLDEN_QUESTIONS = 20
MAX_PRACTICAL_GOLDEN_QUESTIONS = 100

#: Share of the golden set that should be deliberately unanswerable.
#: Without these, the abstention rate is unmeasured, and a system that
#: always answers scores identically to one that knows when to stop.
MIN_UNANSWERABLE_RATIO = 0.15
TARGET_UNANSWERABLE_RATIO = 0.20

#: Metric bands used for colour coding and for the README's commentary.
#: These are presentation thresholds, not claims about the state of the
#: art; they exist so "0.62" is legible at a glance.
METRIC_BAND_FAIR = 0.50
METRIC_BAND_GOOD = 0.70
METRIC_BAND_EXCELLENT = 0.85

# ── Token accounting ──────────────────────────────────────────────────
#: Characters per token, used only to PROJECT spend before a paid run.
#: Deliberately conservative (real English averages nearer 4.0), because
#: the cost guard should over-estimate rather than let a run through that
#: then overspends.
CHARS_PER_TOKEN_ESTIMATE = 3.5

# ── Limits ────────────────────────────────────────────────────────────
#: Question length bounds. The floor rejects "?" and similar; the ceiling
#: stops someone pasting a whole document into the question field, which
#: would displace the retrieved context it is supposed to be asked about.
MIN_QUESTION_CHARS = 3
MAX_QUESTION_CHARS = 1000

#: Pagination ceiling for any list endpoint.
MAX_PAGE_SIZE = 200
DEFAULT_PAGE_SIZE = 25
