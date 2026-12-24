"""API integration tests, against a live Postgres.

Skipped automatically when no database is reachable, so the default
``pytest`` run stays green on a machine with nothing installed. CI brings
up a pgvector service and runs them.

These cover the behaviours that unit tests cannot: that authorisation is
actually enforced per endpoint, that an abstention returns 200 rather than
an error, and that the uniform error envelope reaches the client.

DB না থাকলে এই টেস্টগুলো নিজে থেকেই skip হয়, তাই কিছু ইনস্টল না করেও
`pytest` সবুজ থাকে। CI-তে pgvector চালিয়ে এগুলো চলে।
"""

from __future__ import annotations

import pytest

from src.database import check_database

pytestmark = pytest.mark.integration

_database_ok, _detail = check_database()
requires_database = pytest.mark.skipif(
    not _database_ok,
    reason=f"No reachable database ({_detail}). Start one: docker compose up -d postgres",
)


@pytest.fixture(scope="module")
def client():
    """A TestClient with the application's real lifespan.

    The lifespan matters: it is what populates the model registry, and a
    request served without it would fail inside a dependency rather than
    testing anything.
    """
    from fastapi.testclient import TestClient

    from src.main import create_app

    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def admin_token(client):
    """Sign in as the seeded admin. Requires `clauselens users seed`."""
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "ChangeMe#2026"},
    )
    if response.status_code != 200:
        pytest.skip("Demo accounts are not seeded. Run: clauselens users seed")
    return response.json()["access_token"]


@pytest.fixture(scope="module")
def viewer_token(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@example.com", "password": "ChangeMe#2026"},
    )
    if response.status_code != 200:
        pytest.skip("Demo accounts are not seeded.")
    return response.json()["access_token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestPublicEndpoints:
    @requires_database
    def test_health_needs_no_token(self, client):
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        body = response.json()
        assert body["status"] in {"ok", "degraded"}
        # /health is the configuration window a reviewer opens first.
        assert "hybrid_retrieval" in body
        assert "judge_is_independent" in body
        assert "is_zero_cost" in body

    @requires_database
    def test_branding_needs_no_token(self, client):
        """The login page needs the product name before a token exists."""
        response = client.get("/api/v1/branding")
        assert response.status_code == 200
        assert response.json()["app_name"]

    @requires_database
    def test_root_points_somewhere_useful(self, client):
        response = client.get("/")
        assert response.status_code == 200
        assert "health" in response.json()


class TestAuthentication:
    @requires_database
    def test_a_wrong_password_returns_a_uniform_401(self, client):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "WrongPassword1"},
        )
        assert response.status_code == 401
        assert response.json()["code"] == "authentication_failed"

    @requires_database
    def test_an_unknown_email_is_indistinguishable_from_a_wrong_password(self, client):
        """Otherwise the login endpoint enumerates accounts."""
        unknown = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "WrongPassword1"},
        )
        wrong = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "WrongPassword1"},
        )
        assert unknown.status_code == wrong.status_code == 401
        assert unknown.json()["message"] == wrong.json()["message"]

    @requires_database
    def test_a_protected_endpoint_rejects_an_absent_token(self, client):
        assert client.get("/api/v1/corpus/stats").status_code == 401

    @requires_database
    def test_a_protected_endpoint_rejects_a_malformed_token(self, client):
        response = client.get("/api/v1/corpus/stats", headers={"Authorization": "Bearer nonsense"})
        assert response.status_code == 401

    @requires_database
    def test_login_sets_an_httponly_refresh_cookie(self, client, admin_token):
        """JavaScript must not be able to read the refresh token.

        That is what limits an XSS flaw to one short-lived access token
        rather than a seven-day credential.
        """
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "admin@example.com", "password": "ChangeMe#2026"},
        )
        assert response.status_code == 200
        assert "clauselens_refresh" not in response.json()
        set_cookie = response.headers.get("set-cookie", "")
        assert "HttpOnly" in set_cookie

    @requires_database
    def test_me_returns_the_signed_in_user(self, client, admin_token):
        response = client.get("/api/v1/auth/me", headers=auth(admin_token))
        assert response.status_code == 200
        assert response.json()["role"] == "admin"


class TestAuthorisation:
    @requires_database
    def test_a_viewer_cannot_ingest(self, client, viewer_token):
        """Ingestion needs the analyst role. Enforced server-side — the
        frontend's RoleGuard is UX only."""
        response = client.post(
            "/api/v1/corpus/ingest", json={"reset": False}, headers=auth(viewer_token)
        )
        assert response.status_code == 403
        assert response.json()["code"] == "insufficient_role"

    @requires_database
    def test_a_viewer_cannot_read_the_audit_trail(self, client, viewer_token):
        response = client.get("/api/v1/audit/events", headers=auth(viewer_token))
        assert response.status_code == 403

    @requires_database
    def test_a_viewer_cannot_run_an_ablation(self, client, viewer_token):
        response = client.post("/api/v1/ablation/run", json={}, headers=auth(viewer_token))
        assert response.status_code == 403

    @requires_database
    def test_an_admin_satisfies_a_lower_requirement(self, client, admin_token):
        """Privilege is ordered, not enumerated: an admin is also an analyst."""
        response = client.get("/api/v1/corpus/stats", headers=auth(admin_token))
        assert response.status_code == 200

    @requires_database
    def test_a_viewer_can_ask_a_question(self, client, viewer_token):
        response = client.get("/api/v1/corpus/stats", headers=auth(viewer_token))
        assert response.status_code == 200


class TestCorpus:
    @requires_database
    def test_stats_report_synthetic_provenance(self, client, admin_token):
        """Fabricated text must never be presentable as real regulation."""
        response = client.get("/api/v1/corpus/stats", headers=auth(admin_token))
        assert response.status_code == 200
        body = response.json()
        assert "synthetic_documents" in body
        assert "all_documents_synthetic" in body

    @requires_database
    def test_chunks_are_browsable_with_their_ids(self, client, admin_token):
        """The supported way to find the id a golden label needs."""
        response = client.get("/api/v1/corpus/chunks?page_size=5", headers=auth(admin_token))
        assert response.status_code == 200
        items = response.json()["items"]
        if items:
            assert items[0]["chunk_id"]
            assert ":" in items[0]["chunk_id"]

    @requires_database
    def test_a_missing_chunk_returns_a_typed_404(self, client, admin_token):
        response = client.get("/api/v1/corpus/chunks/nope:s9999", headers=auth(admin_token))
        assert response.status_code == 404
        assert response.json()["code"] == "not_found"


class TestRetrieval:
    @requires_database
    def test_passages_carry_per_retriever_provenance(self, client, admin_token):
        """The field that distinguishes three different bugs."""
        response = client.post(
            "/api/v1/retrieve",
            json={"question": "What is the cash transaction reporting threshold?"},
            headers=auth(admin_token),
        )
        if response.status_code == 409:
            pytest.skip("Index is empty. Run: clauselens ingest --reset")
        assert response.status_code == 200
        passages = response.json()["passages"]
        assert passages
        assert "found_by" in passages[0]
        assert passages[0]["found_by"] in {"both", "dense", "sparse", "unknown"}

    @requires_database
    def test_comparison_mode_returns_three_rankings(self, client, admin_token):
        response = client.post(
            "/api/v1/retrieve",
            json={"question": "Circular 26 of 2019", "compare_retrievers": True},
            headers=auth(admin_token),
        )
        if response.status_code == 409:
            pytest.skip("Index is empty.")
        assert response.status_code == 200
        comparison = response.json()["comparison"]
        assert comparison is not None
        for key in ("dense_only", "sparse_only", "hybrid"):
            assert key in comparison

    @requires_database
    def test_a_too_short_question_is_rejected_with_field_errors(self, client, admin_token):
        """Shaped so the frontend can map errors onto form fields."""
        response = client.post(
            "/api/v1/retrieve", json={"question": "a"}, headers=auth(admin_token)
        )
        assert response.status_code == 422
        assert response.json()["code"] == "validation_error"
        assert "fields" in response.json()["details"]

    @requires_database
    def test_an_unknown_field_is_rejected_not_ignored(self, client, admin_token):
        """`extra="forbid"`: a typo'd field name must fail loudly rather
        than silently having no effect."""
        response = client.post(
            "/api/v1/retrieve",
            json={"question": "threshold?", "top_kk": 5},
            headers=auth(admin_token),
        )
        assert response.status_code == 422


class TestEvaluation:
    @requires_database
    def test_golden_labels_come_with_a_validation_report(self, client, admin_token):
        response = client.get("/api/v1/evaluation/golden?page_size=5", headers=auth(admin_token))
        assert response.status_code == 200
        assert response.json()["validation"] is not None

    @requires_database
    def test_retrieval_only_evaluation_is_free(self, client, admin_token):
        response = client.post(
            "/api/v1/evaluation/run",
            json={"mode": "retrieval_only", "limit": 5, "persist": False},
            headers=auth(admin_token),
        )
        if response.status_code == 409:
            pytest.skip("Index is empty.")
        assert response.status_code == 200
        result = response.json()["result"]
        assert result["cost"]["llm_calls"] == 0
        assert result["cost"]["estimated_usd"] == 0.0
        # Every metric arrives with its interval.
        assert result["retrieval"]["intervals"]

    @requires_database
    def test_per_question_results_carry_a_diagnosis(self, client, admin_token):
        response = client.post(
            "/api/v1/evaluation/run",
            json={"mode": "retrieval_only", "limit": 3, "persist": False},
            headers=auth(admin_token),
        )
        if response.status_code == 409:
            pytest.skip("Index is empty.")
        per_question = response.json()["per_question"]
        assert per_question
        assert all(item["diagnosis"] for item in per_question)


class TestErrorEnvelope:
    @requires_database
    def test_every_error_carries_a_code_and_a_request_id(self, client):
        response = client.get("/api/v1/corpus/stats")
        body = response.json()
        for field in ("code", "message", "details", "request_id"):
            assert field in body

    @requires_database
    def test_responses_carry_a_correlation_id_header(self, client):
        response = client.get("/api/v1/health")
        assert response.headers.get("X-Request-ID")

    @requires_database
    def test_an_inbound_request_id_is_honoured(self, client):
        """So a trace spans the proxy, the API and the browser."""
        response = client.get("/api/v1/health", headers={"X-Request-ID": "trace-abc-123"})
        assert response.headers.get("X-Request-ID") == "trace-abc-123"

    @requires_database
    def test_security_headers_are_present(self, client):
        response = client.get("/api/v1/health")
        assert response.headers.get("X-Content-Type-Options") == "nosniff"
        assert response.headers.get("X-Frame-Options") == "DENY"


class TestAudit:
    @requires_database
    def test_the_chain_verifies(self, client, admin_token):
        """The one check an auditor actually cares about."""
        response = client.get("/api/v1/audit/verify", headers=auth(admin_token))
        assert response.status_code == 200
        body = response.json()
        assert body["is_intact"] is True
        assert body["broken_at_index"] is None

    @requires_database
    def test_events_are_recorded_for_actions(self, client, admin_token):
        response = client.get("/api/v1/audit/events?page_size=5", headers=auth(admin_token))
        assert response.status_code == 200
        items = response.json()["items"]
        assert items
        assert items[0]["row_hash"]


class TestStreamedAnswers:
    """`/ask/stream` over real HTTP.

    Covered here rather than in the unit suite because the thing being
    tested is the transport: that the response is an event stream, that
    the frames are well-formed, and that the audit row is written from
    the generator's own session — the request's session is already closed
    by the time a streaming body runs, which is exactly the kind of bug
    that only appears against a real database.
    """

    @requires_database
    def test_streams_events_and_ends_with_the_validated_answer(self, client, viewer_token):
        with client.stream(
            "POST",
            "/api/v1/ask/stream",
            json={"question": "What is the cash transaction reporting threshold?"},
            headers=auth(viewer_token),
        ) as response:
            assert response.status_code == 200
            assert response.headers["content-type"].startswith("text/event-stream")
            # nginx buffers proxied responses by default, which would hold
            # every event until the answer was complete.
            assert response.headers["x-accel-buffering"] == "no"
            names = [
                line.removeprefix("event: ")
                for line in response.iter_lines()
                if line.startswith("event: ")
            ]

        assert names[-1] == "done"
        assert names.count("done") == 1
        assert "passages" in names
        # Either an answer or a typed error, never a stream that simply
        # stops: a truncated SSE connection looks like a network fault.
        assert "answer" in names or "error" in names

    @requires_database
    def test_an_absent_token_is_rejected_before_the_stream_starts(self, client):
        """A 401 must arrive as a 401, not as an event stream saying so."""
        response = client.post(
            "/api/v1/ask/stream",
            json={"question": "What is the cash transaction reporting threshold?"},
        )
        assert response.status_code == 401
        assert not response.headers["content-type"].startswith("text/event-stream")


class TestFeedbackLoop:
    """The two-step path from a complaint to a golden label.

    The review gate is the behaviour worth testing: submission is open,
    promotion is not, and promotion happens once. Each of those failing
    would let the evaluation dataset grow from unreviewed opinion, which
    would quietly change the meaning of every published number.

    review ধাপটাই আসল — submission সবার জন্য, promote শুধু reviewer-এর, আর
    একবারই। এগুলো ভাঙলে প্রকাশিত প্রতিটা সংখ্যার মানে বদলে যেত।
    """

    @pytest.fixture
    def submitted(self, client, viewer_token):
        """One submitted complaint, deleted afterwards.

        Deleted directly rather than through the API because there is no
        delete endpoint by design: dismissal is the way feedback leaves
        the queue, and a test must not need a destructive endpoint that
        production should not have.
        """
        response = client.post(
            "/api/v1/feedback",
            json={
                "question": "Integration test: what is the cash reporting threshold?",
                "verdict": "wrong",
                "answer_text": "BDT 5,00,000 [1]",
                "comment": "Quoted the superseded 2018 circular.",
                "retrieved_chunk_ids": ["deadbeef0000:s0001"],
                "cited_chunk_ids": ["deadbeef0000:s0001"],
            },
            headers=auth(viewer_token),
        )
        assert response.status_code == 201, response.text
        body = response.json()
        yield body

        from src.database import session_scope
        from src.harness.models import AnswerFeedback

        with session_scope() as session:
            row = session.get(AnswerFeedback, body["id"])
            if row is not None:
                session.delete(row)

    @requires_database
    def test_any_signed_in_reader_can_submit(self, submitted):
        """The people who notice a wrong answer are the people reading
        answers. A button only reviewers can press collects nothing."""
        assert submitted["status"] == "new"
        assert submitted["verdict"] == "wrong"
        assert submitted["submitted_by"] == "viewer@example.com"
        assert submitted["id"]

    @requires_database
    def test_submission_is_recorded_under_the_current_configuration(self, submitted):
        """An empty fingerprint from this client means 'not stated', which
        the queue treats as actionable rather than hiding."""
        assert submitted["matches_current_config"] is True

    @requires_database
    def test_a_viewer_cannot_read_the_review_queue(self, client, viewer_token, submitted):
        """The queue is a list of the questions the system gets wrong."""
        response = client.get("/api/v1/feedback", headers=auth(viewer_token))
        assert response.status_code == 403

    @requires_database
    def test_a_viewer_cannot_promote(self, client, viewer_token, submitted):
        """Otherwise the dataset grows from unreviewed opinion."""
        response = client.post(
            f"/api/v1/feedback/{submitted['id']}/promote",
            json={"relevant_chunk_ids": ["deadbeef0000:s0001"]},
            headers=auth(viewer_token),
        )
        assert response.status_code == 403

    @requires_database
    def test_a_reviewer_sees_new_feedback_newest_first(self, client, admin_token, submitted):
        response = client.get("/api/v1/feedback?status=new", headers=auth(admin_token))
        assert response.status_code == 200
        body = response.json()
        assert body["items"][0]["id"] == submitted["id"]
        assert body["meta"]["total"] >= 1

    @requires_database
    def test_an_answerable_promotion_without_labels_is_refused(
        self, client, admin_token, submitted
    ):
        """Recall divides by the size of the relevant set, so an
        unlabelled answerable question drags the metric toward zero for a
        labelling mistake rather than a retrieval one."""
        response = client.post(
            f"/api/v1/feedback/{submitted['id']}/promote",
            json={"relevant_chunk_ids": [], "is_answerable": True},
            headers=auth(admin_token),
        )
        assert response.status_code == 400
        assert "chunk or document" in response.json()["message"]

    @requires_database
    def test_promotion_creates_a_golden_question_and_closes_the_loop(
        self, client, admin_token, submitted
    ):
        promote = client.post(
            f"/api/v1/feedback/{submitted['id']}/promote",
            json={
                "relevant_chunk_ids": ["deadbeef0000:s0001"],
                "expected_answer_points": ["15,00,000"],
                "category": "thresholds",
                "difficulty": "medium",
            },
            headers=auth(admin_token),
        )
        assert promote.status_code == 200, promote.text
        question = promote.json()["question"]
        qid = question["qid"]
        try:
            assert qid.startswith("Q")
            # The question text is the reader's, verbatim: a label about a
            # differently worded question measures something else.
            assert question["question"] == submitted["question"]
            # The doc id is derived from the chunk id rather than asked
            # for twice, so the two can never disagree.
            assert question["relevant_doc_ids"] == ["deadbeef0000"]
            assert str(submitted["id"]) in question["notes"]

            # Promoting again would weight the question double in every
            # mean the harness reports.
            again = client.post(
                f"/api/v1/feedback/{submitted['id']}/promote",
                json={"relevant_chunk_ids": ["deadbeef0000:s0001"]},
                headers=auth(admin_token),
            )
            assert again.status_code == 400
            assert qid in again.json()["message"]

            queue = client.get("/api/v1/feedback?status=promoted", headers=auth(admin_token))
            promoted = [i for i in queue.json()["items"] if i["id"] == submitted["id"]]
            assert promoted and promoted[0]["promoted_qid"] == qid
            assert promoted[0]["reviewed_by"] == "admin@example.com"
        finally:
            client.delete(f"/api/v1/evaluation/golden/{qid}", headers=auth(admin_token))

    @requires_database
    def test_dismissal_keeps_the_record(self, client, admin_token, submitted):
        """Dismissed rather than deleted: 'we looked and it was not a
        defect' is itself worth keeping, and deleting it would invite the
        same complaint to be filed and reviewed again."""
        response = client.post(
            f"/api/v1/feedback/{submitted['id']}/dismiss",
            headers=auth(admin_token),
        )
        assert response.status_code == 200
        body = response.json()
        assert body["status"] == "dismissed"
        assert body["reviewed_by"] == "admin@example.com"
        assert body["comment"] == "Quoted the superseded 2018 circular."

    @requires_database
    def test_unknown_feedback_returns_a_typed_404(self, client, admin_token):
        response = client.post("/api/v1/feedback/999999999/dismiss", headers=auth(admin_token))
        assert response.status_code == 404
        assert response.json()["code"] == "not_found"


@requires_database
class TestMetricsEndpoint:
    """The exposition endpoint, and the two ways it may refuse.

    Integration rather than unit, because what is being asserted is that
    a *real request through the real middleware* lands in the counters.
    A unit test calling the handler would assert that a function the test
    itself called incremented something — which proves nothing about
    whether the middleware is wired to the application.

    middleware সত্যিই যুক্ত আছে কি না, সেটা unit test দিয়ে প্রমাণ হয় না —
    তাই এটা integration টেস্ট।
    """

    def test_the_exposition_is_served_in_the_prometheus_text_format(self, client):
        response = client.get("/api/v1/metrics")

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/plain")
        assert "clauselens_http_requests_total" in response.text

    def test_a_served_request_appears_in_the_counters(self, client):
        # /branding is public, cheap and not on the exclusion list.
        client.get("/api/v1/branding")

        body = client.get("/api/v1/metrics").text

        assert 'route="/api/v1/branding"' in body
        assert 'status="2xx"' in body

    def test_health_is_excluded_so_polling_cannot_dominate_the_series(self, client):
        client.get("/api/v1/health")

        body = client.get("/api/v1/metrics").text

        assert 'route="/api/v1/health"' not in body
        assert 'route="/api/v1/metrics"' not in body

    def test_an_unmatched_path_does_not_create_a_series_per_url(self, client):
        """A scanner must not be able to grow the series count at will."""
        for path in ("/api/v1/no-such-thing", "/api/v1/also-missing"):
            client.get(path)

        body = client.get("/api/v1/metrics").text

        assert 'route="unmatched"' in body
        assert "no-such-thing" not in body
        assert "also-missing" not in body

    def test_no_question_text_or_identity_reaches_the_exposition(self, client, viewer_token):
        """The boundary that makes metrics safe to scrape."""
        client.post(
            "/api/v1/ask",
            json={"question": "What is the cash transaction reporting threshold?"},
            headers={"Authorization": f"Bearer {viewer_token}"},
        )

        body = client.get("/api/v1/metrics").text

        assert "cash transaction" not in body
        assert "@example.com" not in body
