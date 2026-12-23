"""Core primitives: money, hashing, the audit chain, security, config.

The money tests matter because a regulatory threshold rendered wrongly
reads as a different number to the person checking it. The chain tests
matter because the audit trail's only claim is tamper-evidence, and an
untested chain verifier is a claim with nothing behind it.

টাকার হিসাব আর audit chain — দুটোই এমন জায়গা যেখানে ভুল হলে কোনো error
আসে না, শুধু ভুল তথ্য দেখানো হয়।
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from src.audit.chain import (
    chain_hash,
    verify_chain,
)
from src.auth.constants import Role, role_at_least
from src.auth.security import (
    hash_password,
    verify_password,
)
from src.auth.tokens import (
    create_access_token,
    decode_token,
)
from src.common.hashing import (
    cache_key,
    content_hash,
    short_hash,
)
from src.common.money import (
    extract_amounts,
    format_amount,
    from_minor_units,
    to_decimal,
    to_minor_units,
)
from src.exceptions import CostGuardError


class TestMoney:
    def test_rejects_a_float_outright(self):
        """By the time a float exists the precision is already gone.

        Accepting it would hide the mistake instead of surfacing it.
        """
        with pytest.raises(TypeError, match="float"):
            to_decimal(1.1)

    def test_parses_a_string_exactly(self):
        assert to_decimal("1000000") == Decimal("1000000.00")

    def test_round_trips_through_minor_units(self):
        assert from_minor_units(to_minor_units("12345.67")) == Decimal("12345.67")

    def test_formats_with_south_asian_grouping(self):
        """How the figure appears in the source documents.

        "৳1,000,000" when the document says "10,00,000" reads as a
        different number to the person verifying the answer.
        """
        assert format_amount("1234567") == "৳12,34,567.00"

    def test_formats_with_international_grouping_when_asked(self):
        assert format_amount("1234567", symbol="$", lakh_crore=False) == "$1,234,567.00"

    def test_no_grouping_below_a_thousand(self):
        assert format_amount("999") == "৳999.00"

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            ("BDT 10,00,000 or above", Decimal("1000000.00")),
            ("10 lakh", Decimal("1000000.00")),
            ("1 crore", Decimal("10000000.00")),
            ("BDT 5,00,00,00,000", Decimal("5000000000.00")),
        ],
    )
    def test_extracts_and_normalises_magnitudes(self, text, expected):
        assert expected in extract_amounts(text)

    def test_formatting_variants_normalise_to_one_value(self):
        """What makes the hallucination guard un-defeatable by formatting."""
        assert extract_amounts("BDT 10,00,000") == extract_amounts("10 lakh")

    def test_ignores_section_numbers_and_short_periods(self):
        found = extract_amounts("See Section 4.2, retained for 5 years")
        assert Decimal("4.20") not in found
        assert Decimal("5.00") not in found

    @pytest.mark.parametrize(
        "text",
        [
            "Circular 24 of 2018 was superseded",
            "with effect from 1 January 2020",
            "the 2024 amendment",
            "issued in 1999",
        ],
    )
    def test_ignores_calendar_years(self, text):
        """A year is not an amount, and this corpus is full of years.

        Found in a live run: an answer that correctly cited "Circular 24 of
        2018" was reported as containing a hallucinated monetary figure of
        2018.00. That is a false positive on the one metric whose target is
        0.000 and which gates CI, so it would have been read as a guardrail
        failure rather than as a parsing bug.
        """
        assert extract_amounts(text) == []

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            # The bug this covers: the separator class used to swallow
            # trailing punctuation, so the year carried a comma, failed
            # the "no separators" test, and was reported as a fabricated
            # monetary figure in a live answer.
            ("In 2023, the amendment took effect.", []),
            ("Circular 26 of 2019, as amended, applies.", []),
            # A real grouped amount followed by a comma is still an amount.
            ("The threshold is BDT 15,00,000, effective immediately.", [Decimal("1500000.00")]),
            (
                "Limits of 2,00,000, 5,00,000 and 20,00,000 apply.",
                [Decimal("200000.00"), Decimal("500000.00"), Decimal("2000000.00")],
            ),
        ],
    )
    def test_a_comma_is_a_separator_only_between_digits(self, text, expected):
        assert extract_amounts(text) == expected

    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            # A currency code makes it an amount whatever the digits say.
            ("BDT 2024 is payable", Decimal("2024.00")),
            # So does a grouping separator.
            ("a penalty of 2,024", Decimal("2024.00")),
            # So does a magnitude word.
            ("2024 thousand", Decimal("2024000.00")),
            # Outside the calendar range it is an amount again.
            ("a fee of 2500", Decimal("2500.00")),
        ],
    )
    def test_year_exclusion_stays_narrow(self, text, expected):
        """The exclusion must not swallow a real threshold.

        A false negative here is worse than a false positive: the guardrail
        exists to catch a figure that appears in no retrieved passage, and
        one it cannot see it cannot catch.
        """
        assert expected in extract_amounts(text)


class TestHashing:
    def test_content_hash_normalises_whitespace(self):
        """A re-extracted PDF with different line wrapping is the SAME
        document. Without this, a harmless re-extraction looks brand new
        and every golden label pointing into it stops resolving."""
        assert content_hash("A  B\nC") == content_hash("A B C")

    def test_content_hash_detects_a_real_edit(self):
        assert content_hash("threshold is 10 lakh") != content_hash("threshold is 20 lakh")

    def test_short_hash_is_stable_and_sized(self):
        assert short_hash("file.pdf", 12) == short_hash("file.pdf", 12)
        assert len(short_hash("file.pdf", 12)) == 12

    def test_short_hash_rejects_an_absurd_length(self):
        with pytest.raises(ValueError):
            short_hash("x", 2)

    def test_cache_key_is_order_independent_for_dicts(self):
        assert cache_key({"a": 1, "b": 2}) == cache_key({"b": 2, "a": 1})

    def test_cache_key_changes_with_content(self):
        assert cache_key({"a": 1}) != cache_key({"a": 2})


class TestAuditChain:
    def build_chain(self, payloads):
        rows = []
        previous = None
        for payload in payloads:
            row_hash = chain_hash(previous, payload)
            rows.append((previous, payload, row_hash))
            previous = row_hash
        return rows

    def test_an_intact_chain_verifies(self):
        rows = self.build_chain([{"n": 1}, {"n": 2}, {"n": 3}])
        assert verify_chain(rows) is None

    def test_an_edited_row_is_detected(self):
        rows = self.build_chain([{"n": 1}, {"n": 2}, {"n": 3}])
        rows[1] = (rows[1][0], {"n": 99}, rows[1][2])
        assert verify_chain(rows) == 1

    def test_a_deleted_row_breaks_the_chain(self):
        """Removing history is detectable, which is the whole point."""
        rows = self.build_chain([{"n": 1}, {"n": 2}, {"n": 3}])
        del rows[1]
        assert verify_chain(rows) is not None

    def test_a_reordered_chain_is_detected(self):
        rows = self.build_chain([{"n": 1}, {"n": 2}, {"n": 3}])
        rows[1], rows[2] = rows[2], rows[1]
        assert verify_chain(rows) is not None

    def test_an_empty_chain_verifies_trivially(self):
        assert verify_chain([]) is None

    def test_each_row_commits_to_everything_before_it(self):
        """Editing row 0 changes every later hash, not just its own."""
        original = self.build_chain([{"n": 1}, {"n": 2}])
        altered = self.build_chain([{"n": 0}, {"n": 2}])
        assert original[1][2] != altered[1][2]


class TestRoles:
    def test_privilege_is_ordered_not_equality(self):
        """An admin automatically satisfies an analyst requirement.

        Enumerating allowed roles at each call site is how a new role ends
        up locked out of endpoints it should reach.
        """
        assert role_at_least(Role.ADMIN, Role.ANALYST)
        assert role_at_least(Role.ANALYST, Role.ANALYST)
        assert not role_at_least(Role.VIEWER, Role.ANALYST)

    def test_full_ordering(self):
        order = [Role.VIEWER, Role.ANALYST, Role.REVIEWER, Role.ADMIN]
        for index, role in enumerate(order):
            for lower in order[: index + 1]:
                assert role_at_least(role, lower)
            for higher in order[index + 1 :]:
                assert not role_at_least(role, higher)

    def test_an_unknown_role_is_rejected_not_silently_allowed(self):
        with pytest.raises(ValueError):
            role_at_least("superuser", Role.ADMIN)


class TestSecurity:
    def test_a_password_hash_is_not_the_password(self):
        hashed = hash_password("CorrectHorse1")
        assert "CorrectHorse1" not in hashed
        assert hashed.startswith("$argon2")

    def test_verification_accepts_the_right_password(self):
        assert verify_password("CorrectHorse1", hash_password("CorrectHorse1"))

    def test_verification_returns_false_rather_than_raising(self):
        assert not verify_password("wrong", hash_password("CorrectHorse1"))

    def test_malformed_stored_hash_returns_false(self):
        assert not verify_password("anything", "not-a-hash")

    def test_short_passwords_are_rejected_at_hashing_time(self):
        with pytest.raises(ValueError):
            hash_password("short")

    def test_salting_means_two_hashes_differ(self):
        assert hash_password("CorrectHorse1") != hash_password("CorrectHorse1")

    def test_an_access_token_round_trips(self):
        token, ttl = create_access_token("user-1", "analyst", "a@example.com")
        claims = decode_token(token, "access")
        assert claims["sub"] == "user-1"
        assert claims["role"] == "analyst"
        assert ttl > 0

    def test_a_refresh_token_cannot_be_replayed_as_an_access_token(self):
        """A real and frequently-shipped vulnerability, closed by `typ`."""
        from src.auth.tokens import create_refresh_token
        from src.exceptions import AuthenticationError

        refresh, _jti, _ttl = create_refresh_token("user-1")
        with pytest.raises(AuthenticationError):
            decode_token(refresh, "access")


class TestConfigValidation:
    def test_overlap_at_or_above_size_is_rejected(self, settings):
        """Otherwise the sliding window never advances."""
        with pytest.raises(ValueError, match="smaller than"):
            settings.model_copy(update={"chunk_overlap": 900}).model_validate(
                {**settings.model_dump(), "chunk_size": 800, "chunk_overlap": 900}
            )

    def test_final_top_k_above_retrieval_top_k_is_rejected(self, settings):
        with pytest.raises(ValueError, match="exceeds"):
            type(settings).model_validate(
                {**settings.model_dump(), "retrieval_top_k": 5, "final_top_k": 20}
            )

    def test_wildcard_cors_origin_is_rejected(self, settings):
        """Credentials travel as a cookie, and browsers forbid `*` with
        credentials — a silent failure if not caught here."""
        with pytest.raises(ValueError, match="unsafe"):
            type(settings).model_validate({**settings.model_dump(), "cors_allow_origins": "*"})

    def test_generator_and_judge_resolve_independently(self, settings):
        assert settings.generator_spec.role == "generator"
        assert settings.judge_spec.role == "judge"

    def test_retrieval_fingerprint_covers_what_changes_a_result(self, settings):
        fingerprint = settings.retrieval_fingerprint()
        for key in ("use_hybrid", "use_rerank", "chunk_size", "final_top_k"):
            assert key in fingerprint


class TestCostGuard:
    def test_a_free_run_never_trips_the_guard(self, settings):
        from src.llm.cost import enforce_guard, estimate_run

        estimate = estimate_run(
            n_questions=100,
            specs=[settings.generator_spec],
            mean_prompt_chars=8000,
            settings=settings,
        )
        assert estimate.is_free
        enforce_guard(estimate, settings)  # must not raise

    def test_a_paid_run_over_the_ceiling_is_blocked_before_spending(self, settings):
        """The guard runs BEFORE the first billable call, which is the
        only arrangement in which it costs nothing to trip."""
        from dataclasses import replace

        from src.llm.cost import enforce_guard, estimate_run

        paid = replace(settings.generator_spec, provider="openai", model="gpt-4o", tier="paid")
        estimate = estimate_run(
            n_questions=500,
            specs=[paid, paid],
            mean_prompt_chars=10000,
            settings=settings,
        )
        assert not estimate.is_free
        with pytest.raises(CostGuardError):
            enforce_guard(estimate, settings)

    def test_an_unknown_paid_model_is_priced_pessimistically(self, settings):
        """Treating an unrecognised model as free is how a guard gets
        silently bypassed by a model rename."""
        from dataclasses import replace

        from src.llm.cost import price_for

        unknown = replace(
            settings.generator_spec,
            provider="openai",
            model="gpt-6-unreleased",
            tier="paid",
        )
        price = price_for(unknown, settings)
        assert price.input_per_mtok > 0
