"""``clauselens`` — one command-line entry point for every operation.

The CLI and the HTTP API share every code path that matters. That is a
deliberate constraint, not a convenience: a feature reachable only through
HTTP cannot be scripted, cannot run in CI, and cannot be demonstrated by
someone who cloned the repository and does not want to start a server. A
feature reachable only through the CLI cannot be used by the UI.

So both are thin shells over the same services. If you can do it here, you
can do it over HTTP, and vice versa.

CLI আর API একই কোড ব্যবহার করে — এটা সুবিধা নয়, নিয়ম। শুধু HTTP-তে থাকলে
script বা CI-তে চলে না; শুধু CLI-তে থাকলে UI ব্যবহার করতে পারে না।

    clauselens --help
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.auth.constants import Role
from src.common.logging import configure_logging, get_logger
from src.common.security.secrets import generate_secret
from src.config import get_settings
from src.harness.constants import EvalMode

app = typer.Typer(
    name="clauselens",
    help="Banking compliance RAG with a measurable evaluation harness.",
    no_args_is_help=True,
    add_completion=False,
)
golden_app = typer.Typer(help="Golden dataset: validate, label, sync.", no_args_is_help=True)
audit_app = typer.Typer(help="Audit trail: verify the hash chain.", no_args_is_help=True)
users_app = typer.Typer(help="User management and demo seeding.", no_args_is_help=True)
app.add_typer(golden_app, name="golden")
app.add_typer(audit_app, name="audit")
app.add_typer(users_app, name="users")

console = Console()
log = get_logger(__name__)


# ── Shared helpers ────────────────────────────────────────────────────


def _build_pipeline(
    *,
    session=None,
    store_kind: str | None = None,
    strategy: str | None = None,
    use_hybrid: bool | None = None,
    use_rerank: bool | None = None,
    generation: bool = True,
):
    """Construct a pipeline for CLI use.

    Mirrors the API's dependency wiring, with one difference: the CLI owns
    its own session rather than receiving one per request.
    """
    from src.providers.vector_store import make_store
    from src.rag.service import RAGPipeline

    settings = get_settings()
    kind = store_kind or settings.vector_store
    store = make_store(kind, session=session, strategy=strategy)
    return RAGPipeline(
        store,
        use_hybrid=use_hybrid,
        use_rerank=use_rerank,
        chunking_strategy=strategy,
        enable_generation=generation,
        settings=settings,
    )


def _metric_colour(value: float) -> str:
    """Colour a 0–1 metric so "is 0.62 good?" is answerable at a glance."""
    from src.constants import METRIC_BAND_EXCELLENT, METRIC_BAND_FAIR, METRIC_BAND_GOOD

    if value >= METRIC_BAND_EXCELLENT:
        return "bright_green"
    if value >= METRIC_BAND_GOOD:
        return "green"
    if value >= METRIC_BAND_FAIR:
        return "yellow"
    return "red"


def _fail(message: str, code: int = 1) -> None:
    console.print(f"[bold red]✗[/bold red] {message}")
    raise typer.Exit(code)


# ── secret ────────────────────────────────────────────────────────────


@app.command()
def secret(
    count: Annotated[int, typer.Option(help="How many secrets to print")] = 1,
) -> None:
    """Generate cryptographically strong secrets for backend/.env."""
    for _ in range(count):
        console.print(generate_secret())


# ── health ────────────────────────────────────────────────────────────


@app.command()
def health() -> None:
    """Check every dependency: database, cache, LLM providers, models."""
    configure_logging()
    settings = get_settings()
    from src.database import check_database
    from src.llm.cache import get_answer_cache

    table = Table(title=f"{settings.app_name} — health", show_header=True)
    table.add_column("Component")
    table.add_column("Status")
    table.add_column("Detail", overflow="fold")

    database_ok, database_detail = check_database()
    table.add_row(
        "PostgreSQL",
        "[green]ok[/green]" if database_ok else "[red]FAIL[/red]",
        database_detail if not database_ok else settings.database_url_safe,
    )

    cache_state = get_answer_cache().is_reachable()
    table.add_row(
        "Redis",
        "[green]ok[/green]"
        if cache_state
        else ("[dim]disabled[/dim]" if cache_state is None else "[yellow]unreachable[/yellow]"),
        f"backend={get_answer_cache().backend}",
    )

    if settings.llm_enabled:
        from src.llm.model_loader import build_generator, build_judge

        generator = build_generator(settings)
        ok, detail = generator.health()
        table.add_row(
            f"Generator ({generator.label})",
            "[green]ok[/green]" if ok else "[red]FAIL[/red]",
            detail,
        )
        if settings.judge_enabled:
            judge = build_judge(settings)
            ok, detail = judge.health()
            independence = (
                "[green]independent of the generator[/green]"
                if settings.judge_is_independent
                else (
                    "[yellow]SAME model as the generator — faithfulness will be optimistic[/yellow]"
                )
            )
            table.add_row(
                f"Judge ({judge.label})",
                "[green]ok[/green]" if ok else "[red]FAIL[/red]",
                f"{detail} · {independence}",
            )
    else:
        table.add_row("LLM", "[dim]disabled[/dim]", "LLM_ENABLED=false")

    table.add_row(
        "Cost",
        "[green]$0[/green]" if settings.is_zero_cost else "[yellow]billable[/yellow]",
        f"guard ${settings.max_spend_usd_per_run}/run"
        if settings.cost_guard_enabled
        else "guard disabled",
    )
    console.print(table)
    if not database_ok:
        raise typer.Exit(1)


# ── ingest ────────────────────────────────────────────────────────────


@app.command()
def ingest(
    corpus: Annotated[str | None, typer.Option(help="Directory to ingest")] = None,
    reset: Annotated[bool, typer.Option(help="Clear the index first")] = False,
    strategy: Annotated[str | None, typer.Option(help="fixed | recursive | section")] = None,
    store: Annotated[str | None, typer.Option(help="pgvector | memory | chroma")] = None,
) -> None:
    """Load, chunk, embed and index the corpus."""
    configure_logging()
    settings = get_settings()
    kind = store or settings.vector_store

    if kind != "pgvector":
        # memory/chroma need no database, which is the point of offering them.
        pipeline = _build_pipeline(store_kind=kind, strategy=strategy, generation=False)
        stats = pipeline.ingest_directory(corpus, reset=reset)
    else:
        from src.database import session_scope
        from src.rag.ingestion import IngestService

        with session_scope() as session:
            pipeline = _build_pipeline(
                session=session, store_kind=kind, strategy=strategy, generation=False
            )
            service = IngestService(session, pipeline, settings)
            stats = service.ingest(directory=corpus, reset=reset, strategy=strategy)

    table = Table(title="Ingestion complete", show_header=False)
    for key, value in stats.model_dump(exclude={"warnings"}).items():
        table.add_row(key.replace("_", " "), str(value))
    console.print(table)
    for warning in stats.warnings:
        console.print(f"[yellow]⚠[/yellow]  {warning}")


# ── chunks ────────────────────────────────────────────────────────────


@app.command()
def chunks(
    limit: Annotated[int, typer.Option(help="How many to show")] = 40,
    doc_id: Annotated[str | None, typer.Option(help="Restrict to one document")] = None,
    search: Annotated[str | None, typer.Option(help="Substring filter")] = None,
    store: Annotated[str | None, typer.Option(help="pgvector | memory | chroma")] = None,
) -> None:
    """List indexed chunks with their ids — use this to write golden labels.

    Writing a golden label requires the real chunk id. This is the
    supported way to find it, instead of a shell query against the table.
    """
    configure_logging()
    settings = get_settings()
    kind = store or settings.vector_store

    def render(all_chunks) -> None:
        selected = [
            c
            for c in all_chunks
            if (not doc_id or c.doc_id == doc_id)
            and (not search or search.lower() in c.text.lower())
        ][:limit]
        table = Table(title=f"Chunks ({len(selected)} shown)", show_lines=False)
        table.add_column("chunk_id", style="cyan", no_wrap=True)
        table.add_column("§", no_wrap=True)
        table.add_column("chars", justify="right")
        table.add_column("preview", overflow="ellipsis", max_width=74)
        for chunk in selected:
            table.add_row(
                chunk.chunk_id,
                chunk.section or "-",
                str(chunk.char_count),
                " ".join(chunk.text.split())[:200],
            )
        console.print(table)
        if not selected:
            console.print("[yellow]No chunks matched. Has the corpus been ingested?[/yellow]")

    if kind == "pgvector":
        from src.database import session_scope

        with session_scope() as session:
            render(_build_pipeline(session=session, generation=False).store.all_chunks())
    else:
        pipeline = _build_pipeline(store_kind=kind, generation=False)
        pipeline.ingest_directory(reset=True)
        render(pipeline.store.all_chunks())


# ── ask ───────────────────────────────────────────────────────────────


@app.command()
def ask(
    question: Annotated[
        list[str] | None, typer.Argument(help="Leave empty for interactive mode")
    ] = None,
    store: Annotated[str | None, typer.Option(help="pgvector | memory | chroma")] = None,
    show_passages: Annotated[bool, typer.Option(help="Show retrieved passages")] = True,
) -> None:
    """Ask a question. Shows citations, provenance and timing."""
    configure_logging()
    settings = get_settings()
    kind = store or settings.vector_store

    def render(pipeline, text: str) -> None:
        answer = pipeline.ask(text)
        style = "yellow" if answer.abstained else "green"
        console.print(
            Panel(
                answer.answer,
                title=f"{'Abstained' if answer.abstained else 'Answer'} · {answer.generator}",
                border_style=style,
            )
        )

        if answer.abstained:
            console.print(f"[yellow]Reason:[/yellow] {answer.abstain_reason}")
            if answer.abstain_detail:
                console.print(f"[dim]{answer.abstain_detail}[/dim]")

        if answer.unsupported_amounts:
            # The most serious warning this tool can emit.
            console.print(
                f"[bold red]⚠ HALLUCINATED FIGURE(S):[/bold red] "
                f"{', '.join(answer.unsupported_amounts)} appear in the answer but "
                "not in any retrieved passage."
            )

        if answer.citations:
            console.print("\n[bold]Citations[/bold]")
            for citation in answer.citations:
                section = f" §{citation.section}" if citation.section else ""
                page = f" p.{citation.page}" if citation.page is not None else ""
                console.print(
                    f"  {citation.marker} {citation.doc_title}{section}{page}  "
                    f"[dim]{citation.chunk_id}[/dim]"
                )

        if show_passages and answer.retrieved:
            console.print("\n[bold]Retrieved passages[/bold]")
            for position, item in enumerate(answer.retrieved, start=1):
                provenance = []
                if item.dense_rank:
                    provenance.append(f"dense#{item.dense_rank}")
                if item.sparse_rank:
                    provenance.append(f"sparse#{item.sparse_rank}")
                if item.rerank_score is not None:
                    provenance.append(f"rerank={item.rerank_score:.3f}")
                colour = {"both": "green", "sparse": "yellow", "dense": "cyan"}.get(
                    item.found_by, "white"
                )
                console.print(
                    f"  C{position} [{colour}]{item.found_by:<6}[/{colour}] "
                    f"{item.chunk.citation}  [dim]{' '.join(provenance)}[/dim]"
                )

        console.print(
            f"\n[dim]retrieval {answer.retrieval_ms:.0f} ms · "
            f"generation {answer.generation_ms:.0f} ms · "
            f"{'cached' if answer.cached else 'fresh'}[/dim]"
        )

    def run(pipeline) -> None:
        if pipeline.store.count() == 0:
            _fail("The index is empty. Run: clauselens ingest --reset")
        if question:
            render(pipeline, " ".join(question))
            return
        console.print(
            f"[bold cyan]{settings.app_name}[/bold cyan] — Ctrl-C or an empty line to exit\n"
        )
        while True:
            try:
                text = console.input("[bold]Question:[/bold] ").strip()
            except (KeyboardInterrupt, EOFError):
                break
            if not text:
                break
            render(pipeline, text)
            console.print()

    if kind == "pgvector":
        from src.database import session_scope

        with session_scope() as session:
            run(_build_pipeline(session=session, store_kind=kind))
    else:
        pipeline = _build_pipeline(store_kind=kind)
        pipeline.ingest_directory(reset=True)
        run(pipeline)


# ── compare ───────────────────────────────────────────────────────────


@app.command()
def compare(
    question: Annotated[list[str], typer.Argument(help="The query to compare")],
    k: Annotated[int, typer.Option(help="Results per retriever")] = 5,
    store: Annotated[str | None, typer.Option(help="pgvector | memory | chroma")] = None,
) -> None:
    """Show dense, sparse and hybrid rankings side by side.

    The clearest demonstration of why hybrid retrieval is here. Try it
    with an exact reference such as "Circular 26 of 2019": the passages
    only the sparse retriever found are the ones containing that string.
    """
    configure_logging()
    settings = get_settings()
    text = " ".join(question)
    kind = store or settings.vector_store

    def render(pipeline) -> None:
        comparison = pipeline.compare_retrievers(text, k=k)
        for label, colour in (
            ("dense_only", "cyan"),
            ("sparse_only", "yellow"),
            ("hybrid", "green"),
        ):
            table = Table(title=f"[{colour}]{label}[/{colour}]", show_lines=False)
            table.add_column("#", justify="right")
            table.add_column("score", justify="right")
            table.add_column("found by")
            table.add_column("chunk", no_wrap=True)
            table.add_column("section")
            for item in comparison[label][:k]:
                table.add_row(
                    str(item.final_rank),
                    f"{item.score:.4f}",
                    item.found_by,
                    item.chunk.chunk_id,
                    item.chunk.section or "-",
                )
            console.print(table)

        unique_sparse = comparison["sparse_unique"][:k]
        if unique_sparse:
            console.print(
                "\n[bold yellow]Only the sparse retriever found these[/bold yellow] "
                "[dim](the case for hybrid retrieval, in one line)[/dim]"
            )
            for item in unique_sparse:
                console.print(f"  {item.chunk.chunk_id} §{item.chunk.section or '-'}")
        unique_dense = comparison["dense_unique"][:k]
        if unique_dense:
            console.print("\n[bold cyan]Only the dense retriever found these[/bold cyan]")
            for item in unique_dense:
                console.print(f"  {item.chunk.chunk_id} §{item.chunk.section or '-'}")

    if kind == "pgvector":
        from src.database import session_scope

        with session_scope() as session:
            render(_build_pipeline(session=session, store_kind=kind, generation=False))
    else:
        pipeline = _build_pipeline(store_kind=kind, generation=False)
        pipeline.ingest_directory(reset=True)
        render(pipeline)


# ── evaluate ──────────────────────────────────────────────────────────


@app.command()
def evaluate(
    full: Annotated[bool, typer.Option(help="Also judge answers (spends inference)")] = False,
    store: Annotated[str | None, typer.Option(help="pgvector | memory | chroma")] = None,
    category: Annotated[str | None, typer.Option(help="Restrict to one category")] = None,
    limit: Annotated[int | None, typer.Option(help="First N questions, in qid order")] = None,
    out: Annotated[str | None, typer.Option(help="Write the result as JSON")] = None,
    gate: Annotated[bool, typer.Option(help="Exit non-zero if a metric is below the gate")] = False,
) -> None:
    """Run the golden set and print the full metric report.

    Retrieval-only by default: it is free, and retrieval quality is the
    ceiling on answer quality, so this is the one to run while tuning.
    """
    configure_logging()
    settings = get_settings()
    from src.harness.golden import filter_questions, load_golden
    from src.harness.runner import Evaluator

    console.rule(f"[bold cyan]{settings.app_name} — evaluation")

    questions = filter_questions(load_golden(), category=category, limit=limit)
    kind = store or settings.vector_store

    def run(pipeline) -> tuple:
        evaluator = Evaluator(settings=settings)
        if full:
            return evaluator.evaluate_full(pipeline, questions, "cli")
        return evaluator.evaluate_retrieval(pipeline, questions, "cli")

    if kind == "pgvector":
        from src.database import session_scope

        with session_scope() as session:
            pipeline = _build_pipeline(session=session, store_kind=kind, generation=full)
            if pipeline.store.count() == 0:
                _fail("The index is empty. Run: clauselens ingest --reset")
            result, per_question = run(pipeline)
    else:
        pipeline = _build_pipeline(store_kind=kind, generation=full)
        pipeline.ingest_directory(reset=True)
        result, per_question = run(pipeline)

    _print_result(result, per_question, settings)

    if out:
        path = Path(out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result.model_dump(mode="json"), indent=2))
        console.print(f"[dim]Saved → {path}[/dim]")

    if gate:
        passed, failures = Evaluator(settings=settings).check_gate(result)
        if not passed:
            console.print("\n[bold red]Quality gate FAILED[/bold red]")
            for failure in failures:
                console.print(f"  [red]✗[/red] {failure}")
            raise typer.Exit(1)
        console.print("\n[bold green]Quality gate passed[/bold green]")


def _print_result(result, per_question, settings) -> None:
    """Render a result, with each metric's meaning spelled out.

    The meanings are printed because a table of eight numbers with no
    explanation is not a report — it is a quiz.
    """
    console.print(
        f"[bold]Questions:[/bold] {result.n_questions} "
        f"({result.n_answerable} answerable, {result.n_unanswerable} abstention tests)"
    )
    console.print(f"[bold]Index:[/bold] {result.corpus_chunks} chunks")
    console.print(f"[bold]Config:[/bold] {result.config_fingerprint}")
    console.print(f"[bold]Mode:[/bold] {result.mode}\n")

    meanings = {
        "recall_at_1": "best passage found first",
        "recall_at_3": "found within the top 3",
        "recall_at_5": "found within the top 5 (what the model sees)",
        "recall_at_10": "found within the top 10 — the retrieval CEILING",
        "precision_at_5": "share of the model's context that is relevant",
        "mrr": "how high the first relevant passage ranks",
        "ndcg_at_5": "ranking quality against the ideal ordering",
        "hit_rate": "questions with at least one relevant passage",
    }
    table = Table(title="Retrieval metrics")
    table.add_column("Metric")
    table.add_column("Value", justify="right")
    table.add_column("95% CI", justify="center")
    table.add_column("What it means")
    for name, meaning in meanings.items():
        value = getattr(result.retrieval, name)
        interval = result.retrieval.intervals.get(name)
        table.add_row(
            name,
            f"[{_metric_colour(value)}]{value:.3f}[/{_metric_colour(value)}]",
            f"[{interval.lower:.3f}, {interval.upper:.3f}]" if interval else "—",
            meaning,
        )
    console.print(table)

    if result.answers:
        answer_meanings = {
            "faithfulness": "claims supported by context (LLM-as-judge — a RELATIVE signal)",
            "answer_coverage": "expected key points present (exact substring match)",
            "citation_accuracy": "cited passages that are genuinely relevant (EXACT)",
            "citation_presence": "answerable questions that cited anything",
            "correct_abstention_rate": "unanswerable questions correctly declined",
            "over_abstention_rate": "answerable questions wrongly declined (the COST of caution)",
            "unsupported_amount_rate": "answers with a figure absent from context (should be 0)",
        }
        answers_table = Table(title="Answer quality")
        answers_table.add_column("Metric")
        answers_table.add_column("Value", justify="right")
        answers_table.add_column("What it means")
        for name, meaning in answer_meanings.items():
            value = getattr(result.answers, name)
            # Lower is better for these two, so the colour scale inverts.
            colour = (
                _metric_colour(1.0 - value)
                if name in {"over_abstention_rate", "unsupported_amount_rate"}
                else _metric_colour(value)
            )
            answers_table.add_row(name, f"[{colour}]{value:.3f}[/{colour}]", meaning)
        console.print(answers_table)
        independence = (
            "independent of the generator"
            if result.answers.judge_is_independent
            else "SAME model as the generator"
        )
        console.print(f"[dim]Judge: {result.answers.judge or 'n/a'} · {independence}[/dim]")

    console.print(
        f"\n[bold]Latency:[/bold] mean {result.mean_latency_ms:.0f} ms · "
        f"p95 {result.p95_latency_ms:.0f} ms"
    )
    console.print(
        f"[bold]Cost:[/bold] {result.cost.llm_calls} LLM call(s), "
        f"${result.cost.estimated_usd:.4f}"
        + (" [green](free)[/green]" if result.cost.is_zero_cost else "")
    )

    failures = [q for q in per_question if q.is_answerable and q.reciprocal_rank < 1.0]
    if failures:
        console.print("\n[bold]Questions worth looking at[/bold]")
        worst = sorted(failures, key=lambda q: (q.reciprocal_rank, q.recall_at_5))[:8]
        diag = Table(show_header=True)
        diag.add_column("qid")
        diag.add_column("RR", justify="right")
        diag.add_column("R@5", justify="right")
        diag.add_column("Diagnosis", overflow="fold")
        for item in worst:
            diag.add_row(
                item.qid,
                f"{item.reciprocal_rank:.2f}",
                f"{item.recall_at_5:.2f}",
                item.diagnosis,
            )
        console.print(diag)

    for warning in result.warnings:
        console.print(f"\n[yellow]⚠[/yellow]  {warning}")


# ── ablation ──────────────────────────────────────────────────────────


@app.command()
def ablation(
    full: Annotated[bool, typer.Option(help="Judge answers too (slow, spends inference)")] = False,
    out: Annotated[str | None, typer.Option(help="Write the study as JSON")] = None,
    markdown: Annotated[str | None, typer.Option(help="Write a README-ready table")] = None,
) -> None:
    """Compare retrieval configurations, with significance tests.

    This produces the table that belongs in the README. Never publish a
    figure from it that you have not measured on your own corpus.
    """
    configure_logging()
    settings = get_settings()
    from src.harness.ablation import run_ablation
    from src.harness.golden import filter_questions, load_golden

    console.rule(f"[bold cyan]{settings.app_name} — ablation study")
    console.print(
        "[dim]One index per configuration, in memory (exact search, so a "
        "measured difference cannot be an index artefact).[/dim]\n"
    )

    questions = filter_questions(load_golden())
    study = run_ablation(
        questions,
        mode=EvalMode.FULL if full else EvalMode.RETRIEVAL_ONLY,
        store_kind="memory",
        settings=settings,
    )

    table = Table(title=f"Retrieval configuration comparison (n={study.n_questions})")
    table.add_column("Configuration")
    table.add_column("R@1", justify="right")
    table.add_column("R@3", justify="right")
    table.add_column("R@5", justify="right")
    table.add_column("MRR", justify="right")
    table.add_column("nDCG@5", justify="right")
    table.add_column("ms", justify="right")
    table.add_column("chunks", justify="right")
    table.add_column("scope")

    best_mrr = max(e.result.retrieval.mrr for e in study.entries)
    for entry in study.entries:
        metrics = entry.result.retrieval
        label = entry.config.name
        if entry.is_baseline:
            label = f"{label} [dim](baseline)[/dim]"
        if metrics.mrr == best_mrr:
            label = f"[bold green]{label} ★[/bold green]"
        table.add_row(
            label,
            f"{metrics.recall_at_1:.3f}",
            f"{metrics.recall_at_3:.3f}",
            f"{metrics.recall_at_5:.3f}",
            f"{metrics.mrr:.3f}",
            f"{metrics.ndcg_at_5:.3f}",
            f"{entry.result.mean_latency_ms:.0f}",
            str(entry.chunks_indexed),
            "[yellow]doc[/yellow]" if entry.document_level_scoring else "chunk",
        )
    console.print(table)

    console.print("\n[bold]Change against the baseline[/bold]")
    for entry in study.entries:
        if entry.is_baseline:
            continue
        mrr_delta = entry.deltas.get("mrr", 0.0)
        recall_delta = entry.deltas.get("recall_at_5", 0.0)
        arrow = (
            "[green]▲[/green]"
            if mrr_delta > 0
            else ("[red]▼[/red]" if mrr_delta < 0 else "[dim]=[/dim]")
        )
        significance = ""
        for test in entry.significance:
            if test.metric == "mrr":
                marker = (
                    "[green]significant[/green]"
                    if test.is_significant
                    else "[dim]not significant[/dim]"
                )
                significance = f"  p={test.p_value:.4f} {marker}  d={test.effect_size:+.2f}"
        scope = " [yellow](document-level scoring)[/yellow]" if entry.document_level_scoring else ""
        console.print(
            f"  {arrow} {entry.config.name:<36} MRR {mrr_delta:+.3f}   "
            f"R@5 {recall_delta:+.3f}{significance}{scope}"
        )

    console.print("\n[bold]Findings[/bold] [dim](generated from the numbers above)[/dim]")
    for finding in study.findings:
        console.print(f"  • {finding}")

    if out:
        path = Path(out)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(study.model_dump(mode="json"), indent=2))
        console.print(f"\n[dim]Saved → {path}[/dim]")

    if markdown:
        path = Path(markdown)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_ablation_markdown(study, settings))
        console.print(f"[dim]Markdown table → {path}[/dim]")

    console.print(
        "\n[bold yellow]Paste your own measured numbers into the README. "
        "Never publish a figure you have not measured.[/bold yellow]"
    )


def _ablation_markdown(study, settings) -> str:
    """Render the study as a README-ready Markdown table.

    Generated rather than hand-copied, so the published table cannot drift
    from the measurement that produced it.
    """
    lines = [
        "<!-- GENERATED by `clauselens ablation --markdown`. Do not edit by hand. -->",
        f"<!-- Measured {study.run_at:%Y-%m-%d %H:%M} · "
        f"corpus {study.corpus_documents} docs · n={study.n_questions} questions -->",
        "",
        "| Configuration | R@1 | R@3 | R@5 | MRR | nDCG@5 | ms | chunks | scoring |",
        "|---|---:|---:|---:|---:|---:|---:|---:|:--|",
    ]
    best = max(e.result.retrieval.mrr for e in study.entries)
    for entry in study.entries:
        m = entry.result.retrieval
        name = entry.config.name
        if m.mrr == best:
            name = f"**{name}**"
        if entry.is_baseline:
            name = f"{name} _(baseline)_"
        lines.append(
            f"| {name} | {m.recall_at_1:.3f} | {m.recall_at_3:.3f} | "
            f"{m.recall_at_5:.3f} | {m.mrr:.3f} | {m.ndcg_at_5:.3f} | "
            f"{entry.result.mean_latency_ms:.0f} | {entry.chunks_indexed} | "
            f"{'document' if entry.document_level_scoring else 'chunk'} |"
        )

    lines += ["", "**Significance against the baseline** (paired permutation test):", ""]
    lines += [
        "| Configuration | Metric | Baseline | Variant | Δ | p | Significant | Cohen's d |",
        "|---|---|---:|---:|---:|---:|:--|---:|",
    ]
    for entry in study.entries:
        for test in entry.significance:
            lines.append(
                f"| {entry.config.name} | {test.metric} | {test.baseline_mean:.3f} | "
                f"{test.variant_mean:.3f} | {test.delta:+.3f} | {test.p_value:.4f} | "
                f"{'yes' if test.is_significant else 'no'} | {test.effect_size:+.2f} |"
            )

    lines += ["", "**Findings**", ""]
    lines += [f"- {finding}" for finding in study.findings]
    lines += [
        "",
        f"_Measured with {settings.embedding_model} embeddings"
        + (f", {settings.reranker_model} reranking" if settings.use_rerank else "")
        + f". {study.n_questions} hand-labelled questions, "
        f"{settings.eval_permutation_samples} permutations, α={settings.eval_significance_alpha}._",
    ]
    return "\n".join(lines) + "\n"


# ── golden ────────────────────────────────────────────────────────────


@golden_app.command("validate")
def golden_validate(
    store: Annotated[str | None, typer.Option(help="pgvector | memory | chroma")] = None,
) -> None:
    """Check that every golden label resolves against the live index.

    Catches the most common evaluation bug in RAG work: a chunking-strategy
    change invalidates every chunk id, recall silently collapses, and it
    looks exactly like a retriever regression.
    """
    configure_logging()
    settings = get_settings()
    from src.harness.golden import load_golden, summarise, validate_golden

    questions = load_golden()
    kind = store or settings.vector_store

    if kind == "pgvector":
        from src.database import session_scope

        with session_scope() as session:
            known = _build_pipeline(session=session, generation=False).store.all_chunk_ids()
    else:
        pipeline = _build_pipeline(store_kind=kind, generation=False)
        pipeline.ingest_directory(reset=True)
        known = pipeline.store.all_chunk_ids()

    report = validate_golden(questions, known, settings=settings)
    composition = summarise(questions)

    table = Table(title="Golden dataset", show_header=False)
    table.add_row("total questions", str(report.total_questions))
    table.add_row("answerable", str(report.answerable))
    table.add_row("abstention tests", f"{report.unanswerable} ({report.unanswerable_ratio:.0%})")
    table.add_row("multi-chunk answers", str(composition["multi_chunk"]))
    table.add_row("indexed chunks", str(len(known)))
    table.add_row("active strategy", settings.chunking_strategy)
    table.add_row(
        "labels resolve",
        "[green]yes[/green]"
        if report.is_valid
        else f"[red]NO — {report.missing_chunk_refs} missing[/red]",
    )
    console.print(table)

    by_category = Table(title="By category")
    by_category.add_column("category")
    by_category.add_column("count", justify="right")
    for name, count in sorted(composition["by_category"].items()):
        by_category.add_row(name, str(count))
    console.print(by_category)

    for issue in report.issues[:15]:
        detail = issue.problem or f"missing: {', '.join(issue.missing_chunk_ids[:4])}"
        console.print(f"  [red]✗[/red] {issue.qid}: {detail}")
    for warning in report.warnings:
        console.print(f"  [yellow]⚠[/yellow] {warning}")

    if not report.is_valid:
        raise typer.Exit(1)
    console.print("\n[bold green]Every label resolves against the index.[/bold green]")


@golden_app.command("sync")
def golden_sync(
    direction: Annotated[str, typer.Option(help="file_to_db | db_to_file")] = "file_to_db",
) -> None:
    """Move golden labels between the JSONL file and the database.

    The file is reviewable in a pull request and travels with the
    repository; the table carries an edit history and is what the API
    serves. Both exist on purpose, and this is the bridge.
    """
    configure_logging()
    from sqlalchemy import select

    from src.database import session_scope
    from src.harness.golden import load_golden, save_golden
    from src.harness.models import GoldenQuestion as GoldenRow

    with session_scope() as session:
        if direction == "file_to_db":
            questions = load_golden()
            existing = {row.qid: row for row in session.execute(select(GoldenRow)).scalars()}
            created = updated = 0
            for question in questions:
                row = existing.get(question.qid)
                if row is None:
                    session.add(
                        GoldenRow(
                            qid=question.qid,
                            question=question.question,
                            relevant_chunk_ids=question.relevant_chunk_ids,
                            relevant_doc_ids=question.relevant_doc_ids,
                            expected_answer_points=question.expected_answer_points,
                            is_answerable=question.is_answerable,
                            category=question.category,
                            difficulty=question.difficulty,
                            notes=question.notes,
                            labelled_by="cli",
                        )
                    )
                    created += 1
                else:
                    row.question = question.question
                    row.relevant_chunk_ids = question.relevant_chunk_ids
                    row.relevant_doc_ids = question.relevant_doc_ids
                    row.expected_answer_points = question.expected_answer_points
                    row.is_answerable = question.is_answerable
                    row.category = question.category
                    row.difficulty = question.difficulty
                    row.notes = question.notes
                    updated += 1
            console.print(f"[green]✓[/green] file → database: {created} created, {updated} updated")
        else:
            from src.harness.schemas import GoldenQuestion

            rows = session.execute(select(GoldenRow).order_by(GoldenRow.qid)).scalars().all()
            if not rows:
                _fail(
                    "The golden table is empty. Run: clauselens golden sync --direction file_to_db"
                )
            questions = [
                GoldenQuestion(
                    qid=row.qid,
                    question=row.question,
                    relevant_chunk_ids=list(row.relevant_chunk_ids or []),
                    relevant_doc_ids=list(row.relevant_doc_ids or []),
                    expected_answer_points=list(row.expected_answer_points or []),
                    is_answerable=row.is_answerable,
                    category=row.category,
                    difficulty=row.difficulty,
                    notes=row.notes,
                )
                for row in rows
            ]
            path = save_golden(questions)
            console.print(f"[green]✓[/green] database → file: {len(questions)} questions → {path}")


@golden_app.command("suggest")
def golden_suggest(
    chunk_id: Annotated[str, typer.Argument(help="The chunk to draft questions from")],
) -> None:
    """Draft candidate golden questions from one passage, using the LLM.

    The output is a DRAFT FOR A HUMAN TO VERIFY, never a label.
    Auto-generated ground truth measures the generator's agreement with
    itself — circular reasoning with extra steps. Read every suggestion,
    check the figures against the passage, and only then write a label.

    এগুলো শুধু খসড়া। স্বয়ংক্রিয় label দিয়ে eval করা মানে নিজের সাথে নিজের
    তুলনা — সেটা মূল্যায়ন নয়।
    """
    configure_logging()
    settings = get_settings()
    from src.database import session_scope
    from src.llm import prompts
    from src.llm.model_loader import build_generator

    with session_scope() as session:
        pipeline = _build_pipeline(session=session, generation=False)
        chunk = pipeline.store.get(chunk_id)
    if chunk is None:
        _fail(f"Chunk '{chunk_id}' not found. List them with: clauselens chunks")

    console.print(Panel(chunk.text, title=f"{chunk.citation}  ({chunk.chunk_id})"))
    client = build_generator(settings)
    try:
        data = client.complete_json(
            prompts.golden_suggestion_prompt(
                passage=chunk.text,
                section=chunk.section or "-",
                doc_title=chunk.doc_title,
            )
        )
    except Exception as exc:
        _fail(f"Suggestion failed: {exc}")

    console.print(
        "\n[bold yellow]DRAFTS — verify every one before using it as a label[/bold yellow]\n"
    )
    for index, item in enumerate(data.get("questions", []), start=1):
        console.print(f"[bold]{index}.[/bold] {item.get('question')}")
        console.print(f"   expected points: {item.get('expected_answer_points')}")
        console.print(f"   category: {item.get('category')} · difficulty: {item.get('difficulty')}")
        console.print(
            f'   [dim]{{"qid":"Qxxx","question":{json.dumps(item.get("question"))},'
            f'"relevant_chunk_ids":["{chunk.chunk_id}"],'
            f'"relevant_doc_ids":["{chunk.doc_id}"],'
            f'"expected_answer_points":{json.dumps(item.get("expected_answer_points", []))},'
            f'"is_answerable":true,"category":"{item.get("category")}",'
            f'"difficulty":"{item.get("difficulty")}","notes":""}}[/dim]\n'
        )


# ── audit ─────────────────────────────────────────────────────────────


@audit_app.command("verify")
def audit_verify(
    limit: Annotated[int | None, typer.Option(help="Verify only the most recent N rows")] = None,
) -> None:
    """Recompute the audit hash chain and report any tampering."""
    configure_logging()
    from src.audit.service import AuditService
    from src.database import session_scope

    with session_scope() as session:
        rows_checked, broken_index, broken_id = AuditService(session).verify(limit)

    if rows_checked == 0:
        console.print("[yellow]The audit trail is empty — nothing to verify.[/yellow]")
        return
    if broken_index is None:
        console.print(
            f"[bold green]✓ Chain intact[/bold green] — {rows_checked} row(s) verified.\n"
            "[dim]This is tamper-EVIDENT, not tamper-proof: a party with write "
            "access to the database could recompute the whole chain.[/dim]"
        )
        return
    console.print(
        f"[bold red]✗ CHAIN BROKEN[/bold red] at index {broken_index} (row id {broken_id}).\n"
        "A row was edited or deleted after it was written."
    )
    raise typer.Exit(1)


@audit_app.command("tail")
def audit_tail(
    limit: Annotated[int, typer.Option(help="How many events to show")] = 20,
) -> None:
    """Show the most recent audit events."""
    configure_logging()
    from src.audit.service import AuditService
    from src.database import session_scope

    with session_scope() as session:
        rows, total = AuditService(session).recent(limit=limit)

    table = Table(title=f"Audit trail — {total} event(s) total")
    table.add_column("id", justify="right")
    table.add_column("when")
    table.add_column("action")
    table.add_column("actor")
    table.add_column("summary", overflow="fold")
    for row in rows:
        table.add_row(
            str(row.id),
            f"{row.occurred_at:%Y-%m-%d %H:%M:%S}",
            row.action,
            row.actor_email or "-",
            row.summary,
        )
    console.print(table)


# ── users ─────────────────────────────────────────────────────────────


@users_app.command("seed")
def users_seed() -> None:
    """Create the demo accounts from backend/.env.

    Refuses to run when ``APP_ENV=production``. Seeding known credentials
    into a production database would be the single worst thing this
    command could do, so it is prevented rather than discouraged.
    """
    configure_logging()
    settings = get_settings()
    if settings.app_env == "production":
        _fail("Refusing to seed demo accounts with APP_ENV=production.")

    from sqlalchemy import select

    from src.auth.models import User
    from src.auth.service import AuthService
    from src.database import session_scope

    accounts = [
        (settings.demo_admin_email, settings.demo_admin_password, Role.ADMIN, "Demo Admin"),
        (
            settings.demo_reviewer_email,
            settings.demo_reviewer_password,
            Role.REVIEWER,
            "Demo Reviewer",
        ),
        (settings.demo_analyst_email, settings.demo_analyst_password, Role.ANALYST, "Demo Analyst"),
        (settings.demo_viewer_email, settings.demo_viewer_password, Role.VIEWER, "Demo Viewer"),
    ]

    table = Table(title="Demo accounts")
    table.add_column("email")
    table.add_column("role")
    table.add_column("status")

    with session_scope() as session:
        service = AuthService(session, settings)
        for email, password, role, name in accounts:
            existing = session.execute(
                select(User).where(User.email == email.lower())
            ).scalar_one_or_none()
            if existing is not None:
                table.add_row(email, str(role), "[dim]already exists[/dim]")
                continue
            service.create_user(email=email, full_name=name, password=password, role=role)
            table.add_row(email, str(role), "[green]created[/green]")

    console.print(table)
    console.print(
        "[yellow]These are development credentials from backend/.env. "
        "Change them before any deployment.[/yellow]"
    )


@users_app.command("create")
def users_create(
    email: Annotated[str, typer.Option(prompt=True)],
    full_name: Annotated[str, typer.Option(prompt=True)],
    password: Annotated[str, typer.Option(prompt=True, hide_input=True)],
    role: Annotated[str, typer.Option(help="viewer | analyst | reviewer | admin")] = "viewer",
) -> None:
    """Create a user interactively."""
    configure_logging()
    from src.auth.service import AuthService
    from src.database import session_scope

    with session_scope() as session:
        user = AuthService(session).create_user(
            email=email, full_name=full_name, password=password, role=Role(role)
        )
        console.print(f"[green]✓[/green] Created {user.email} with role {user.role}")


@users_app.command("list")
def users_list() -> None:
    """List all users."""
    configure_logging()
    from sqlalchemy import select

    from src.auth.models import User
    from src.database import session_scope

    with session_scope() as session:
        rows = session.execute(select(User).order_by(User.created_at)).scalars().all()

    table = Table(title=f"Users ({len(rows)})")
    table.add_column("email")
    table.add_column("name")
    table.add_column("role")
    table.add_column("active")
    table.add_column("last login")
    for row in rows:
        table.add_row(
            row.email,
            row.full_name,
            row.role,
            "yes" if row.is_active else "[red]no[/red]",
            f"{row.last_login_at:%Y-%m-%d %H:%M}" if row.last_login_at else "-",
        )
    console.print(table)


# ── corpus tooling ────────────────────────────────────────────────────


@app.command("fetch-corpus")
def fetch_corpus(
    list_sources: Annotated[
        bool, typer.Option("--list", help="Print the source list and exit")
    ] = False,
) -> None:
    """Show where to obtain genuinely public regulatory documents.

    This command deliberately **does not download anything**. Scraping a
    regulator's website from a portfolio project is inconsiderate at best
    and may breach its terms at worst, and a URL hardcoded today is a dead
    link in six months. What it does is tell you exactly where to look and
    what the rules are.

    এই কমান্ড কিছু ডাউনলোড করে না — regulator-এর সাইট scrape করা উচিত নয়,
    আর hardcoded URL ছয় মাসে মরে যায়। এটা শুধু বলে দেয় কোথায় খুঁজতে হবে।
    """
    sources = [
        ("BFIU (Bangladesh)", "AML/CFT circulars and guidelines", "bfiu.org.bd"),
        ("Bangladesh Bank", "Banking regulation circulars", "bb.org.bd"),
        ("BIS / Basel Committee", "Basel III framework documents", "bis.org/bcbs"),
        ("FATF", "The 40 Recommendations, guidance papers", "fatf-gafi.org"),
        ("EBA", "EU banking guidelines", "eba.europa.eu"),
        ("ECB", "Banking supervision guides", "bankingsupervision.europa.eu"),
    ]
    table = Table(title="Publicly published regulatory sources")
    table.add_column("Publisher")
    table.add_column("What")
    table.add_column("Where")
    for publisher, what, where in sources:
        table.add_row(publisher, what, where)
    console.print(table)

    console.print(
        Panel(
            "[bold]Rules, not suggestions.[/bold]\n\n"
            "1. Use only PUBLISHED documents. Never an internal, "
            "confidential or customer document — not your employer's, not "
            "anyone's.\n"
            "2. Check each publisher's terms of use before redistributing. "
            "Reading a public PDF is not the same as committing it to a "
            "public repository.\n"
            "3. Prefer linking to adding the file. A README line saying "
            "which documents were used is better than a repository full of "
            "someone else's PDFs.\n"
            "4. State the corpus provenance in the README, always.\n\n"
            "[bold]Then:[/bold]\n"
            f"  cp your-document.pdf {get_settings().corpus_path}/\n"
            "  clauselens ingest --reset\n"
            "  clauselens golden validate   # labels will need re-pointing\n"
            "  clauselens chunks --limit 200\n"
            "  clauselens golden suggest <chunk_id>",
            title="Using real documents",
            border_style="yellow",
        )
    )
    if list_sources:
        raise typer.Exit(0)


@app.command()
def reindex(
    yes: Annotated[bool, typer.Option("--yes", help="Skip the confirmation prompt")] = False,
) -> None:
    """Re-embed the entire corpus after an embedding-model change.

    Required when ``EMBEDDING_MODEL`` or ``EMBEDDING_DIM`` changes: stored
    vectors from a different model are not comparable with new ones, and
    comparing them produces a perfectly ordinary number that means
    nothing. Destructive — every chunk is deleted and rebuilt.

    মডেল বদলালে পুরোনো ভেক্টর অর্থহীন হয়ে যায়, কিন্তু কোনো error আসে না।
    তাই পুরোটা আবার তৈরি করতে হয়।
    """
    configure_logging()
    settings = get_settings()

    console.print(
        Panel(
            f"This DELETES every chunk and re-embeds the corpus with:\n\n"
            f"  provider: {settings.embedding_provider}\n"
            f"  model:    {settings.embedding_model}\n"
            f"  dim:      {settings.embedding_dim}\n\n"
            "If EMBEDDING_DIM differs from the pgvector column width, the "
            "column itself must be migrated first — the error message will "
            "say so.",
            title="Re-index",
            border_style="red",
        )
    )
    if not yes and not typer.confirm("Proceed?"):
        raise typer.Exit(0)

    from src.database import session_scope
    from src.rag.ingestion import IngestService

    with session_scope() as session:
        pipeline = _build_pipeline(session=session, generation=False)
        stats = IngestService(session, pipeline, settings).ingest(reset=True)
    console.print(f"[green]✓[/green] Re-indexed {stats.chunks_created} chunks")


@app.command("device-info")
def device_info(
    load_models: Annotated[
        bool, typer.Option(help="Actually load the models to confirm placement")
    ] = True,
) -> None:
    """Show which hardware each model ACTUALLY runs on.

    Reports what the host offers, what was requested, and — with
    ``--load-models`` — what the loaded models report as their own device.

    That last column is the one that matters. A request is not a result:
    ask for ``cuda`` on a machine with no NVIDIA driver and the app falls
    back to CPU, so a latency figure quoted from the request rather than
    the outcome describes hardware that never ran.

    কী চাওয়া হয়েছে আর কী আসলে চলছে — দুটো আলাদা। শেষ কলামটাই আসল।
    """
    configure_logging()
    settings = get_settings()

    # ── What the host offers ──
    host = Table(title="This host", show_header=True)
    host.add_column("Accelerator")
    host.add_column("Available")
    host.add_column("Detail", overflow="fold")

    try:
        import torch

        host.add_row("PyTorch", "[green]yes[/green]", torch.__version__)

        cuda_ok = torch.cuda.is_available()
        if cuda_ok:
            names = ", ".join(
                torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())
            )
            detail = f"{torch.cuda.device_count()} device(s): {names}"
        else:
            # torch.version.cuda is None in a CPU-only build, which is the
            # distinction between "no GPU here" and "this torch cannot use
            # one at all" — worth separating, because the fixes differ.
            detail = (
                "CPU-only PyTorch build"
                if torch.version.cuda is None
                else "CUDA build, but no usable device"
            )
        host.add_row(
            "NVIDIA CUDA",
            "[green]yes[/green]" if cuda_ok else "[dim]no[/dim]",
            detail,
        )

        mps_backend = getattr(torch.backends, "mps", None)
        mps_ok = bool(mps_backend and torch.backends.mps.is_available())
        host.add_row(
            "Apple Silicon MPS",
            "[green]yes[/green]" if mps_ok else "[dim]no[/dim]",
            "Metal, unified memory" if mps_ok else "not an Apple Silicon host",
        )
        host.add_row("CPU", "[green]yes[/green]", f"{torch.get_num_threads()} threads")
    except ImportError:
        host.add_row(
            "PyTorch",
            "[yellow]absent[/yellow]",
            'the [local] extra is not installed — pip install -e ".[local]"',
        )

    console.print(host)

    # ── In-process PyTorch models ──
    torch_table = Table(title="In-process models (TORCH_DEVICE)", show_header=True)
    torch_table.add_column("Model")
    torch_table.add_column("Requested")
    torch_table.add_column("Resolved")
    torch_table.add_column("Actually on", style="bold")

    requested = settings.torch_device
    resolved = settings.resolve_torch_device() or "auto-detect"

    if load_models and settings.embedding_provider == "local":
        from src.llm.embeddings import build_provider

        provider = build_provider(settings)
        actual = getattr(provider, "device", "n/a")
        torch_table.add_row(
            f"Embedder · {settings.embedding_model.split('/')[-1]}",
            requested,
            str(resolved),
            str(actual),
        )
    else:
        torch_table.add_row(
            f"Embedder · {settings.embedding_provider}",
            requested,
            str(resolved),
            "[dim]not loaded[/dim]",
        )

    if settings.use_rerank and load_models:
        from src.llm.reranker import CrossEncoderReranker

        reranker = CrossEncoderReranker(settings=settings)
        torch_table.add_row(
            f"Reranker · {settings.reranker_model.split('/')[-1]}",
            requested,
            str(resolved),
            str(reranker.device),
        )
    elif settings.use_rerank:
        torch_table.add_row("Reranker", requested, str(resolved), "[dim]not loaded[/dim]")
    else:
        torch_table.add_row(
            "Reranker", "[dim]—[/dim]", "[dim]—[/dim]", "[dim]USE_RERANK=false[/dim]"
        )

    console.print(torch_table)
    console.print(
        f"[dim]rerank batch size: {settings.effective_rerank_batch_size}"
        + (
            " (TORCH_RERANK_BATCH_SIZE override)"
            if settings.torch_rerank_batch_size
            else " (RERANKER_BATCH_SIZE)"
        )
        + f" · PyTorch threads: {settings.torch_threads or 'runtime default'}[/dim]"
    )

    # ── Ollama ──
    llm = Table(title="Generator and judge (LLM_ACCELERATOR)", show_header=True)
    llm.add_column("Setting")
    llm.add_column("Value")
    llm.add_column("Note", overflow="fold")

    if settings.llm_provider in {"gemini", "openai", "anthropic"}:
        llm.add_row(
            "provider",
            settings.llm_provider,
            "A cloud provider — it runs on someone else's hardware, so the "
            "accelerator settings are ignored entirely.",
        )
        console.print(llm)
        return
    if settings.llm_provider == "echo":
        llm.add_row("provider", "echo", "Offline stub. No model, no accelerator.")
        console.print(llm)
        return

    options = settings.ollama_compute_options()
    llm.add_row(
        "LLM_ACCELERATOR",
        settings.llm_accelerator,
        "auto sends nothing — Ollama decides, which is usually right"
        if settings.llm_accelerator == "auto"
        else f"sent as {options}",
    )
    llm.add_row(
        "num_gpu",
        str(options.get("num_gpu", "[dim]not sent[/dim]")),
        "layers offloaded to the GPU; 999 means 'all that fit'",
    )
    llm.add_row("main_gpu", str(settings.llm_main_gpu), "ignored on Apple Silicon")
    llm.add_row(
        "num_thread",
        str(settings.llm_cpu_threads or "[dim]not sent[/dim]"),
        "CPU threads for the parts that stay on CPU",
    )
    console.print(llm)

    # ── What Ollama itself reports ──
    # The authoritative answer: Ollama's own PROCESSOR assignment, not
    # what we asked for. "100% GPU" vs "60%/40% CPU/GPU" is the real
    # outcome, and it is the only way to know a request was honoured.
    try:
        import httpx

        with httpx.Client(timeout=5.0) as client:
            running = client.get(f"{settings.ollama_host.rstrip('/')}/api/ps")
            running.raise_for_status()
            models = running.json().get("models", [])

        if not models:
            console.print(
                "\n[dim]No model is currently resident in Ollama. Ask a question "
                "first, then re-run this — Ollama reports placement only for a "
                "loaded model.[/dim]"
            )
            return

        actual = Table(title="What Ollama reports (authoritative)")
        actual.add_column("Model")
        actual.add_column("Size", justify="right")
        actual.add_column("On GPU", justify="right")
        actual.add_column("Placement", style="bold")
        for entry in models:
            total = int(entry.get("size", 0))
            on_gpu = int(entry.get("size_vram", 0))
            share = (on_gpu / total * 100) if total else 0.0
            placement = (
                "[green]100% GPU[/green]"
                if share >= 99.5
                else (
                    "[yellow]CPU only[/yellow]"
                    if share < 0.5
                    else f"[yellow]{share:.0f}% GPU[/yellow]"
                )
            )
            actual.add_row(
                str(entry.get("name", "?")),
                f"{total / 1e9:.1f} GB",
                f"{on_gpu / 1e9:.1f} GB",
                placement,
            )
        console.print(actual)
    except Exception as exc:  # a status report must never fail the command
        console.print(f"\n[dim]Could not query Ollama: {type(exc).__name__}[/dim]")


@app.command()
def version() -> None:
    """Print the version and the active configuration summary."""
    from . import __version__

    settings = get_settings()
    console.print(f"[bold]{settings.app_long_name}[/bold] v{__version__}")
    console.print(f"  author     {settings.author_name} · {settings.author_github_url}")
    console.print(f"  env        {settings.app_env}")
    console.print(f"  store      {settings.vector_store}")
    console.print(f"  embeddings {settings.embedding_provider}:{settings.embedding_model}")
    console.print(f"  generator  {settings.generator_spec.label} ({settings.llm_tier})")
    console.print(
        f"  judge      {settings.judge_spec.label}"
        + ("" if settings.judge_is_independent else " [yellow](not independent)[/yellow]")
    )
    console.print(f"  zero cost  {settings.is_zero_cost}")


def main() -> None:
    """Console-script entry point."""
    try:
        app()
    except KeyboardInterrupt:
        console.print("\n[dim]Interrupted.[/dim]")
        sys.exit(130)


if __name__ == "__main__":
    main()
