"""Query-side preprocessing: what happens to a question before retrieval.

Separate from ``retrieval/`` because the two answer different questions.
``retrieval/`` decides which passages match a query; this decides what the
query IS. Mixing them makes "did rewriting help, or did fusion help?"
unanswerable, and that question is the entire reason this stage exists as
an ablation configuration rather than as an always-on behaviour.

প্রশ্নটা retrieval-এ যাওয়ার আগে কী হবে — সেটাই এখানে। কোনটা কাজে দিল তা
আলাদা করে মাপা যায় বলেই আলাদা রাখা।
"""

from src.rag.preprocessing.query_rewrite import (
    QueryRewriter,
    RewrittenQuery,
    expand_regulatory_terms,
)

__all__ = ["QueryRewriter", "RewrittenQuery", "expand_regulatory_terms"]
