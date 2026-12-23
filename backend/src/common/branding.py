"""Branding, resolved from configuration into one serialisable object.

Why this exists as a module rather than inline strings: the product name,
the institution, the author links and the jurisdiction appear in the API
metadata, the OpenAPI description, exported evaluation reports, the system
prompt and the frontend footer. Six places. Reading them from one function
means renaming the product is a single ``.env`` edit, as promised in the
README, instead of a search-and-replace that misses two spots.

ব্র্যান্ডিং এক জায়গা থেকেই আসে — ``.env`` বদলালেই API, রিপোর্ট, প্রম্পট
আর UI, সবখানে নাম বদলে যায়।
"""

from __future__ import annotations

from typing import Any

from src.config import Settings, get_settings


def branding_payload(settings: Settings | None = None) -> dict[str, Any]:
    """Public identity. Safe to serve unauthenticated."""
    s = settings or get_settings()
    return {
        "app_name": s.app_name,
        "app_long_name": s.app_long_name,
        "app_short_name": s.app_short_name,
        "tagline": s.app_tagline,
        "organisation": {"name": s.org_name, "short_name": s.org_short_name},
        "author": {
            "name": s.author_name,
            "github_url": s.author_github_url,
            "linkedin_url": s.author_linkedin_url,
        },
        "repo_url": s.repo_url,
        "support_email": s.support_email,
        "jurisdiction": {
            "name": s.jurisdiction,
            "regulator": s.regulator_name,
            "regulator_long_name": s.regulator_long_name,
            "currency_code": s.currency_code,
            "currency_symbol": s.currency_symbol,
            "display_timezone": s.display_timezone,
        },
        "synthetic_corpus_banner": s.synthetic_corpus_banner,
    }


def api_description(settings: Settings | None = None) -> str:
    """The OpenAPI description shown at ``/docs``.

    Written for a reviewer who opens the docs page before reading any
    code: it states what the system does, what it refuses to do, and that
    the shipped corpus is fabricated — the three things that must not be
    discoverable only by reading source.
    """
    s = settings or get_settings()
    corpus_note = (
        "\n\n**Sample corpus is SYNTHETIC.** The documents shipped with this "
        "repository are fabricated for demonstration. They imitate the "
        "structure of published regulation and must never be cited as "
        "actual regulatory text."
        if s.synthetic_corpus_banner
        else ""
    )
    return (
        f"**{s.app_long_name}**\n\n"
        f"_{s.app_tagline}_\n\n"
        "Hybrid retrieval (BM25 + dense vectors fused by Reciprocal Rank "
        "Fusion) with cross-encoder reranking, mandatory citations, and "
        "abstention when the corpus does not support an answer.\n\n"
        "The point of the project is the **evaluation harness**: "
        "Recall@k, MRR and nDCG against a hand-labelled golden set, "
        "faithfulness and citation accuracy on answers, bootstrap "
        "confidence intervals, and a significance-tested ablation across "
        "retrieval configurations.\n\n"
        f"Jurisdiction context: {s.jurisdiction} ({s.regulator_name})."
        f"{corpus_note}\n\n"
        f"Author: [{s.author_name}]({s.author_github_url}) · "
        f"[Source]({s.repo_url})"
    )
