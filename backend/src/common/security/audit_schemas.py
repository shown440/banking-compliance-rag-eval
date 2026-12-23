"""The vocabulary of auditable actions.

Append-only and hash-chained, so this list is effectively the set of
questions an auditor can ask of the system. It lives in
``common/security`` because every domain emits into the same trail — auth,
corpus, query and evaluation alike — and a per-domain copy would let two
domains disagree about what an action is called.

এই তালিকাটাই ঠিক করে একজন auditor সিস্টেমকে কী কী প্রশ্ন করতে পারবে।
"""

from __future__ import annotations

from enum import StrEnum


class AuditAction(StrEnum):
    """Every action worth reconstructing after the fact.

    The audit table is append-only and hash-chained, so this list is
    effectively the set of questions an auditor can ask of the system.
    """

    LOGIN_SUCCEEDED = "login_succeeded"
    LOGIN_FAILED = "login_failed"
    LOGOUT = "logout"
    TOKEN_REFRESHED = "token_refreshed"
    USER_CREATED = "user_created"
    USER_ROLE_CHANGED = "user_role_changed"
    CORPUS_INGESTED = "corpus_ingested"
    CORPUS_RESET = "corpus_reset"
    DOCUMENT_DELETED = "document_deleted"
    QUESTION_ASKED = "question_asked"
    ANSWER_ABSTAINED = "answer_abstained"
    GOLDEN_QUESTION_CREATED = "golden_question_created"
    GOLDEN_QUESTION_UPDATED = "golden_question_updated"
    GOLDEN_QUESTION_DELETED = "golden_question_deleted"
    EVAL_RUN_STARTED = "eval_run_started"
    EVAL_RUN_COMPLETED = "eval_run_completed"
    ABLATION_RUN_COMPLETED = "ablation_run_completed"
    CONFIG_INSPECTED = "config_inspected"
    ANSWER_FEEDBACK_SUBMITTED = "answer_feedback_submitted"
    #: A promotion changes the golden set, which changes every published
    #: metric. It is audited separately from an ordinary label edit so
    #: "where did this question come from?" is answerable.
    ANSWER_FEEDBACK_PROMOTED = "answer_feedback_promoted"
    ANSWER_FEEDBACK_DISMISSED = "answer_feedback_dismissed"
