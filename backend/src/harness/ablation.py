"""Ablation study: which design choices actually help, with numbers.

This produces the most persuasive artefact in the repository — a table
showing what each component is worth, measured on the same golden set and
the same corpus, with a p-value next to every difference.

Three things make it honest rather than decorative:

1. **One component varies at a time.** Everything else is held fixed,
   including the embedder instance (so the cache is shared and no
   configuration is advantaged by a warm cache).
2. **Significance testing.** A delta without a p-value is not a finding.
   Two configurations are evaluated on the same questions, so the paired
   permutation test applies and has real power at n=32.
3. **A declared limitation.** Changing the chunking strategy changes every
   chunk id, so chunk-level labels stop resolving. Those configurations
   are scored at **document level** and flagged, rather than being
   silently compared against labels that cannot match.

৩ নম্বরটা গুরুত্বপূর্ণ: chunking বদলালে chunk_id বদলায়, তাই chunk-স্তরের
label আর মেলে না। ওই config-গুলো document-স্তরে মাপা হয় আর সেটা স্পষ্ট
করে লেখা থাকে — চুপচাপ ভুল তুলনা করা হয় না।
"""

from __future__ import annotations

import time
import uuid

from src.common.logging import get_logger
from src.config import Settings, get_settings
from src.harness.constants import EvalMode
from src.harness.metrics import per_question_scores
from src.harness.runner import Evaluator
from src.harness.schemas import (
    AblationConfig,
    AblationEntry,
    AblationStudy,
    GoldenQuestion,
)
from src.harness.stats import compare_configurations
from src.llm.embeddings import Embedder
from src.providers.vector_store import make_store
from src.rag.constants import ChunkingStrategy
from src.rag.extraction import load_corpus
from src.rag.semantic.chunks import chunk_corpus
from src.rag.service import RAGPipeline

log = get_logger(__name__)

#: The default study. Each entry isolates ONE decision, and the rationale
#: is carried in the data so the results table explains itself.
#:
#: The ordering is deliberate: the baseline first, then one addition at a
#: time, then the chunking variants. Read top to bottom, the table tells
#: the story of the design.
DEFAULT_CONFIGS: tuple[AblationConfig, ...] = (
    AblationConfig(
        name="dense only",
        use_hybrid=False,
        use_rerank=False,
        chunking_strategy=ChunkingStrategy.SECTION,
        rationale="Baseline — what almost every RAG tutorial builds.",
    ),
    AblationConfig(
        name="dense + rerank",
        use_hybrid=False,
        use_rerank=True,
        chunking_strategy=ChunkingStrategy.SECTION,
        rationale="Isolates reranking: does a cross-encoder fix ordering alone?",
    ),
    AblationConfig(
        name="hybrid (BM25+dense)",
        use_hybrid=True,
        use_rerank=False,
        chunking_strategy=ChunkingStrategy.SECTION,
        rationale="Isolates hybrid retrieval: does lexical matching add recall?",
    ),
    AblationConfig(
        name="hybrid + rerank",
        use_hybrid=True,
        use_rerank=True,
        chunking_strategy=ChunkingStrategy.SECTION,
        rationale="Both together — the shipped default.",
    ),
    AblationConfig(
        name="hybrid + rerank + MMR",
        use_hybrid=True,
        use_rerank=True,
        use_mmr=True,
        chunking_strategy=ChunkingStrategy.SECTION,
        rationale="Does diversity help, or just cost latency on sectioned text?",
    ),
    AblationConfig(
        name="hybrid + rerank, shallow pool (k=3)",
        use_hybrid=True,
        use_rerank=True,
        chunking_strategy=ChunkingStrategy.SECTION,
        retrieval_top_k=3,
        rationale=(
            "Retrieval depth, which bounds everything downstream: a reranker "
            "cannot promote a passage that was never fetched. Included so the "
            "study contains at least one change large enough to measure, which "
            "demonstrates that the significance test fires when a difference "
            "is real rather than only ever reporting null."
        ),
    ),
    AblationConfig(
        name="hybrid + rerank + term expansion",
        use_hybrid=True,
        use_rerank=True,
        chunking_strategy=ChunkingStrategy.SECTION,
        query_rewrite="expand",
        rationale=(
            "Deterministic query expansion: does appending the drafting "
            "vocabulary a question implies ('how long do we keep' → "
            "'retained', 'retention period') find passages the question's own "
            "words miss? Free and reproducible, so if it helps at all it is "
            "the cheapest win in the study."
        ),
    ),
    AblationConfig(
        name="hybrid + rerank + HyDE",
        use_hybrid=True,
        use_rerank=True,
        chunking_strategy=ChunkingStrategy.SECTION,
        query_rewrite="hyde",
        rationale=(
            "Hypothetical Document Embeddings: retrieve with a generated "
            "provision rather than with the question. The premise is that an "
            "answer sits closer to an answer than a question does. The risk, "
            "specific to this corpus, is that the hypothetical paraphrases "
            "away the circular number that discriminates — so this is the one "
            "configuration in the study that is expected to be able to HURT, "
            "and it costs a full generation per query."
        ),
    ),
    AblationConfig(
        name="hybrid + rerank, fixed chunks",
        use_hybrid=True,
        use_rerank=True,
        chunking_strategy=ChunkingStrategy.FIXED,
        rationale="Chunking variant — a fixed window ignores document structure.",
    ),
    AblationConfig(
        name="hybrid + rerank, recursive chunks",
        use_hybrid=True,
        use_rerank=True,
        chunking_strategy=ChunkingStrategy.RECURSIVE,
        rationale="Chunking variant — natural boundaries, but structure-blind.",
    ),
)

#: Metrics the significance test is run on. Restricted to three to limit
#: multiple-comparison inflation; see stats.compare_configurations.
SIGNIFICANCE_METRICS = ("recall_at_5", "mrr", "ndcg_at_5")


def _document_ids_for(question: GoldenQuestion) -> set[str]:
    """The documents a question's answer lives in."""
    return set(question.relevant_doc_ids) or {
        chunk_id.split(":")[0] for chunk_id in question.relevant_chunk_ids
    }


def run_ablation(
    questions: list[GoldenQuestion],
    *,
    configs: tuple[AblationConfig, ...] | None = None,
    corpus_dir: str | None = None,
    store_kind: str = "memory",
    mode: EvalMode = EvalMode.RETRIEVAL_ONLY,
    embedder: Embedder | None = None,
    settings: Settings | None = None,
) -> AblationStudy:
    """Build one index per configuration and evaluate each.

    ``store_kind`` defaults to ``memory`` for two reasons, both of which
    affect validity and not merely speed:

    * an in-memory store does **exact** nearest-neighbour search, so a
      measured difference cannot be an artefact of an approximate index
      missing a true neighbour in one configuration but not another;
    * seven index builds against Postgres would be dominated by I/O, which
      makes the study slow enough that it stops being run.
    """
    s = settings or get_settings()
    chosen_configs = configs or DEFAULT_CONFIGS
    study_started = time.perf_counter()

    documents = load_corpus(corpus_dir)
    # One embedder across every configuration, so the embedding cache is
    # shared. Otherwise the first configuration pays for embedding the
    # whole corpus and the rest run warm — which would show up as a
    # latency difference that has nothing to do with retrieval design.
    shared_embedder = embedder or Embedder(settings=s)
    shared_embedder.verify_dimension()

    entries: list[AblationEntry] = []
    baseline_scores: dict[str, list[float]] | None = None
    baseline_name = chosen_configs[0].name

    for config in chosen_configs:
        log.info("── Ablation: %s ──", config.name)
        build_started = time.perf_counter()

        store = make_store(store_kind)
        pipeline = RAGPipeline(
            store,
            embedder=shared_embedder,
            use_hybrid=config.use_hybrid,
            use_rerank=config.use_rerank,
            use_mmr=config.use_mmr,
            chunking_strategy=config.chunking_strategy,
            retrieval_top_k=config.retrieval_top_k,
            query_rewrite=config.query_rewrite,
            # HyDE needs a generator even in retrieval-only mode: the
            # rewrite IS a generation. Without this the configuration
            # would silently fall back to the plain question and the row
            # would report "HyDE" while measuring something else.
            #
            # HyDE-র জন্য retrieval-only mode-এও generator লাগে — rewrite
            # নিজেই একটা generation।
            enable_generation=(mode is EvalMode.FULL or config.query_rewrite == "hyde"),
            settings=s,
        )

        chunks = chunk_corpus(documents, config.chunking_strategy, s.chunk_size, s.chunk_overlap)
        pipeline.ingest_chunks(chunks, reset=True)
        build_seconds = round(time.perf_counter() - build_started, 2)

        # ── Scoring granularity ──
        # A configuration that re-chunks the corpus produces chunk ids the
        # golden labels do not contain, so it is scored on DOCUMENT ids
        # instead — both sides projected, which keeps recall@k meaningful.
        # The flag travels on the result row, so the table declares it.
        document_level = config.chunking_strategy is not ChunkingStrategy.SECTION

        evaluator = Evaluator(settings=s)
        if mode is EvalMode.FULL:
            result, _ = evaluator.evaluate_full(pipeline, questions, config.name, validate=False)
        else:
            result, _ = evaluator.evaluate_retrieval(
                pipeline,
                questions,
                config.name,
                validate=False,
                document_level=document_level,
            )

        # Per-question scores, for the paired significance test. Computed
        # at the SAME granularity as the aggregate above — comparing a
        # chunk-level mean against document-level samples would be
        # arithmetic on two different measurements.
        scores = _recompute_scores(pipeline, questions, s, document_level=document_level)

        entry = AblationEntry(
            config=config,
            result=result,
            is_baseline=(config.name == baseline_name),
            chunks_indexed=len(chunks),
            index_build_seconds=build_seconds,
            document_level_scoring=document_level,
        )

        if baseline_scores is None:
            baseline_scores = scores
        else:
            baseline_result = entries[0].result
            entry.deltas = {
                "recall_at_1": round(
                    result.retrieval.recall_at_1 - baseline_result.retrieval.recall_at_1, 4
                ),
                "recall_at_5": round(
                    result.retrieval.recall_at_5 - baseline_result.retrieval.recall_at_5, 4
                ),
                "recall_at_10": round(
                    result.retrieval.recall_at_10 - baseline_result.retrieval.recall_at_10, 4
                ),
                "mrr": round(result.retrieval.mrr - baseline_result.retrieval.mrr, 4),
                "ndcg_at_5": round(
                    result.retrieval.ndcg_at_5 - baseline_result.retrieval.ndcg_at_5, 4
                ),
                "mean_latency_ms": round(
                    result.mean_latency_ms - baseline_result.mean_latency_ms, 1
                ),
            }
            # A configuration scored at document level is not comparable
            # with a chunk-level baseline, so no significance test is run
            # rather than one that would be invalid.
            if not document_level:
                entry.significance = compare_configurations(
                    baseline_scores, scores, metrics=SIGNIFICANCE_METRICS, settings=s
                )

        entry.result.config_name = config.name
        entries.append(entry)

    best_mrr = max(entries, key=lambda e: e.result.retrieval.mrr)
    best_recall = max(entries, key=lambda e: e.result.retrieval.recall_at_5)

    study = AblationStudy(
        study_id=uuid.uuid4().hex[:16],
        entries=entries,
        baseline_name=baseline_name,
        best_by_mrr=best_mrr.config.name,
        best_by_recall_at_5=best_recall.config.name,
        n_questions=len(questions),
        corpus_documents=len(documents),
        total_duration_seconds=round(time.perf_counter() - study_started, 2),
    )
    study.findings = derive_findings(study)
    return study


def _recompute_scores(
    pipeline: RAGPipeline,
    questions: list[GoldenQuestion],
    settings: Settings,
    *,
    document_level: bool = False,
) -> dict[str, list[float]]:
    """Per-question metric scores for one configuration.

    Retrieval is run a second time here rather than threading the first
    run's results through the evaluator. That costs one extra retrieval
    pass per configuration — milliseconds on an in-memory store — and buys
    a clean separation: the evaluator reports aggregates, the ablation
    computes the paired samples, and neither has to know the other's
    internals.
    """
    pairs = []
    for question in questions:
        retrieved = pipeline.retrieve(question.question, k=settings.eval_recall_ceiling_k)
        if document_level:
            retrieved_ids = list(dict.fromkeys(item.chunk.doc_id for item in retrieved))
            relevant = _document_ids_for(question)
        else:
            retrieved_ids = [item.chunk.chunk_id for item in retrieved]
            relevant = set(question.relevant_chunk_ids)
        pairs.append((retrieved_ids, relevant))
    return per_question_scores(pairs)


def derive_findings(study: AblationStudy) -> list[str]:
    """Generate the study's conclusions FROM the numbers.

    Written by code, never typed by hand. Hand-written conclusions drift
    away from the table above them the first time the numbers change, and
    then the prose is confidently wrong — which is worse than no prose.

    Each finding names the metric, the delta and, where available, the
    p-value, so a reader can check the claim against the table.

    উপসংহার কোড থেকেই তৈরি হয়, হাতে লেখা হয় না — হাতে লিখলে সংখ্যা বদলালে
    লেখাটা ভুল হয়ে যায়, আর কেউ খেয়াল করে না।
    """
    findings: list[str] = []
    if not study.entries:
        return findings

    by_name = {entry.config.name: entry for entry in study.entries}
    baseline = study.entries[0]

    def significance_for(entry: AblationEntry, metric: str) -> str:
        for test in entry.significance:
            if test.metric == metric:
                verdict = "significant" if test.is_significant else "NOT significant"
                return f"p={test.p_value:.4f}, {verdict} at α={test.alpha}"
        return "no significance test (document-level scoring)"

    # ── Hybrid retrieval ──
    hybrid = by_name.get("hybrid (BM25+dense)")
    if hybrid:
        delta = hybrid.deltas.get("mrr", 0.0)
        direction = "improved" if delta > 0 else "did not improve"
        findings.append(
            f"Hybrid retrieval (BM25 + dense, RRF-fused) {direction} MRR by "
            f"{delta:+.3f} over the dense-only baseline "
            f"({significance_for(hybrid, 'mrr')}). On regulatory text the "
            "mechanism is exact-reference matching: circular numbers and "
            "section identifiers are near-identical in embedding space but "
            "legally distinct."
        )

    # ── Reranking, measured in isolation ──
    rerank_only = by_name.get("dense + rerank")
    if rerank_only:
        mrr_delta = rerank_only.deltas.get("mrr", 0.0)
        recall_delta = rerank_only.deltas.get("recall_at_10", 0.0)
        if abs(recall_delta) < 0.01 and mrr_delta > 0.01:
            findings.append(
                f"Reranking improved MRR by {mrr_delta:+.3f} while leaving "
                f"Recall@10 essentially unchanged ({recall_delta:+.3f}) — exactly "
                "the expected signature: a cross-encoder reorders what retrieval "
                "already found and cannot recover what it missed."
            )
        else:
            findings.append(
                f"Reranking changed MRR by {mrr_delta:+.3f} and Recall@10 by "
                f"{recall_delta:+.3f} ({significance_for(rerank_only, 'mrr')})."
            )

    # ── The shipped default ──
    both = by_name.get("hybrid + rerank")
    if both:
        findings.append(
            f"The shipped configuration (hybrid + rerank) reached Recall@5 "
            f"{both.result.retrieval.recall_at_5:.3f} and MRR "
            f"{both.result.retrieval.mrr:.3f}, versus "
            f"{baseline.result.retrieval.recall_at_5:.3f} / "
            f"{baseline.result.retrieval.mrr:.3f} for dense-only "
            f"({significance_for(both, 'recall_at_5')} on Recall@5). Latency cost: "
            f"{both.deltas.get('mean_latency_ms', 0.0):+.0f} ms per query."
        )

    # ── MMR ──
    mmr = by_name.get("hybrid + rerank + MMR")
    if mmr and both:
        mmr_delta = round(mmr.result.retrieval.mrr - both.result.retrieval.mrr, 4)
        latency_delta = round(mmr.result.mean_latency_ms - both.result.mean_latency_ms, 1)
        verdict = "is not worth its cost on this corpus" if mmr_delta <= 0.005 else "helped"
        findings.append(
            f"MMR diversity {verdict}: MRR {mmr_delta:+.3f} for "
            f"{latency_delta:+.0f} ms. Section-aware chunks already contain little "
            "duplication, so there is little redundancy for MMR to remove — which "
            "is why it ships disabled."
        )

    # ── Chunking ──
    chunking_entries = [e for e in study.entries if e.document_level_scoring]
    if chunking_entries:
        findings.append(
            "Chunking variants ("
            + ", ".join(e.config.name.split(", ")[-1] for e in chunking_entries)
            + ") are scored on DOCUMENT ids, because changing the strategy "
            "changes every chunk id and chunk-level labels cannot resolve. Both "
            "the retrieved list and the relevant set are projected, so the "
            "question becomes 'did the right DOCUMENT appear in the top k'. "
            "That is a strictly easier question than the chunk-level one, so "
            "these rows read higher and are comparable with each other but NOT "
            "with the chunk-level rows above — a stated limitation, not a "
            "hidden one."
        )
        section_rows = [e for e in study.entries if not e.document_level_scoring]
        if section_rows:
            best_section = max(section_rows, key=lambda e: e.result.retrieval.mrr)
            best_chunking = max(chunking_entries, key=lambda e: e.result.retrieval.mrr)
            findings.append(
                f"Among chunking variants, '{best_chunking.config.name}' scored "
                f"highest (MRR {best_chunking.result.retrieval.mrr:.3f}); the "
                f"section-aware default scored MRR "
                f"{best_section.result.retrieval.mrr:.3f} at chunk level. The "
                "section strategy also produced "
                f"{best_section.chunks_indexed} chunks versus "
                f"{best_chunking.chunks_indexed}, so its passages are smaller and "
                "more precisely citable."
            )

    # ── Retrieval depth ──
    shallow = by_name.get("hybrid + rerank, shallow pool (k=3)")
    if shallow:
        recall_delta = shallow.deltas.get("recall_at_5", 0.0)
        findings.append(
            f"Cutting the candidate pool to k=3 changed Recall@5 by "
            f"{recall_delta:+.3f} ({significance_for(shallow, 'recall_at_5')}). "
            "This is the bound every later stage sits under: reranking reorders "
            "what retrieval found and can never recover what it missed, so "
            "Recall at the candidate depth is the ceiling on answer quality."
        )

    # ── Saturation: the finding that governs how to read everything above ──
    saturated_tests = [
        test
        for entry in study.entries[1:]
        for test in entry.significance
        if test.baseline_is_saturated
    ]
    if saturated_tests:
        baseline_recall = baseline.result.retrieval.recall_at_1
        mdes = [
            test.minimum_detectable_effect
            for test in saturated_tests
            if test.minimum_detectable_effect == test.minimum_detectable_effect
        ]
        typical_mde = round(sum(mdes) / len(mdes), 3) if mdes else float("nan")
        findings.insert(
            0,
            "READ THIS FIRST — the retrieval task on this corpus is "
            f"SATURATED. The dense-only baseline already places a relevant "
            f"passage first on {baseline_recall:.1%} of questions, so no "
            "configuration has headroom to demonstrate an advantage, and the "
            "differences in the table are noise. With "
            f"{study.n_questions} questions this set could only have detected a "
            f"difference of about {typical_mde:+.3f} or larger; every observed "
            "delta is smaller than that. The correct conclusion is 'not "
            "measurable on this corpus', NOT 'these components are "
            "equivalent'. Resolving them needs a larger and harder corpus — "
            "thousands of chunks with near-duplicate distractors — and more "
            "labelled questions.",
        )

    # ── Honest null results ──
    insignificant = [
        entry
        for entry in study.entries[1:]
        if entry.significance and not any(test.is_significant for test in entry.significance)
    ]
    if insignificant:
        answerable = study.entries[0].result.n_answerable
        findings.append(
            f"Changes that did NOT reach significance on this {answerable}-question "
            "answerable set: "
            + ", ".join(f"'{e.config.name}'" for e in insignificant)
            + ". Reported because a null result is a result. Each row's "
            "minimum detectable effect says how large a difference this set "
            "COULD have resolved — where the observed delta is smaller than "
            "that figure, the experiment was underpowered rather than the "
            "component useless. Those are opposite conclusions and the "
            "distinction is not optional."
        )

    return findings
