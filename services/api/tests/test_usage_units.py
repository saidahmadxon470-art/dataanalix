"""Pieces of Phase 21 that need no database: estimates, prices, and what a refusal says."""

import asyncio
import uuid
from datetime import UTC, datetime

import pytest
from pg8000.exceptions import DatabaseError

from app.ai.base import CompletionRequest, Message
from app.ai.service import CHARS_PER_TOKEN, NOT_PROCESSED, estimate_tokens
from app.errors import (
    AILimitReached,
    AIRejected,
    LimitReached,
    error_body,
    limit_from_database_error,
)
from app.usage.meter import Cost, Meter, Reservation, price_micros


def ask(text, **kwargs):
    return CompletionRequest(messages=[Message(role="user", content=text)], **kwargs)


def test_the_token_estimate_is_an_upper_bound_of_input_plus_the_output_ceiling():
    assert estimate_tokens(ask("x" * 30), 100) == 30 // CHARS_PER_TOKEN + 100
    assert estimate_tokens(ask("x" * 31), 100) == 11 + 100  # rounded up, never down
    with_schema = ask("x" * 30, json_schema={"type": "object"})
    assert estimate_tokens(with_schema, 0) > estimate_tokens(ask("x" * 30), 0)


def test_a_provider_that_did_nothing_is_not_charged_but_one_that_may_have_is():
    assert {"ai_rate_limited", "ai_unavailable", "ai_misconfigured", "ai_bad_request"} == set(
        NOT_PROCESSED
    )
    for may_have_cost in ("ai_timeout", "ai_bad_response", "ai_failed", "cancelled"):
        assert may_have_cost not in NOT_PROCESSED


@pytest.mark.parametrize(
    ("tokens_in", "tokens_out", "price_in", "price_out", "micros"),
    [
        (1000, 500, 2_000_000, 8_000_000, 6000),  # $0.002 + $0.004
        (0, 0, 2_000_000, 8_000_000, 0),
        (1, 0, 2_000_000, 8_000_000, 2),  # 2 millionths of a dollar
        (1, 0, 1, 1, 0),  # rounded to the nearest millionth
        (3, 0, 150_000, 0, 0),
        (4, 0, 150_000, 0, 1),
        (12_000_000, 3_000_000, 2_000_000, 8_000_000, 48_000_000),
    ],
)
def test_cost_is_whole_millionths_from_prices_per_million_tokens(
    tokens_in, tokens_out, price_in, price_out, micros
):
    assert price_micros(tokens_in, tokens_out, price_in, price_out) == micros


class NoDatabase:
    """A database that fails the test if anything asks it for a price."""

    def one(self, *args, **kwargs):
        raise AssertionError("no price should be looked up")


@pytest.mark.parametrize(
    "cost", [Cost("p", "m", None, None), Cost("p", "m", 5, None), Cost("p", "m", None, 5)]
)
def test_a_cost_is_unknown_when_the_provider_gave_no_token_counts(cost):
    assert Meter._cost(NoDatabase(), cost) == (None, "unknown")


def test_no_cost_at_all_for_work_that_has_none():
    assert Meter._cost(NoDatabase(), None) == (None, None)


class OnePrice:
    def __init__(self, row):
        self.row, self.asked = row, []

    def one(self, query, **params):
        self.asked.append(params)
        return self.row


def test_a_model_without_a_price_has_an_unknown_cost_not_a_guess():
    db = OnePrice(None)
    assert Meter._cost(db, Cost("openai", "some-new-model", 10, 10)) == (None, "unknown")
    assert db.asked == [{"provider": "openai", "model": "some-new-model"}]


def test_a_priced_model_has_an_estimated_cost():
    db = OnePrice({"i": 2_000_000, "o": 8_000_000})
    assert Meter._cost(db, Cost("openai", "gpt-4.1", 1000, 500)) == (6000, "estimated")


def test_a_limit_refusal_says_which_limit_and_when_it_resets():
    resets = datetime(2026, 12, 21, tzinfo=UTC)
    refused = LimitReached("ai_requests", "day", 30, 30, resets)
    assert (refused.status_code, refused.code) == (429, "limit_ai_requests")
    assert refused.details == [
        {
            "metric": "ai_requests",
            "period": "day",
            "used": 30,
            "limit": 30,
            "resets_at": "2026-12-21T00:00:00+00:00",
        }
    ]
    assert "AI request" in refused.message
    assert error_body(refused.code, refused.message, refused.details)["error"]["details"]


def test_the_operator_wide_ceiling_does_not_reveal_other_peoples_usage():
    refused = AILimitReached("ai_global", "day", 1999, 2000, datetime(2026, 12, 21, tzinfo=UTC))
    assert refused.details[0]["used"] is None and refused.details[0]["limit"] is None
    assert "1999" not in refused.message and "2000" not in refused.message
    assert refused.code == "limit_ai_global"


def test_an_ai_limit_is_an_ai_rejection_so_optional_ai_steps_carry_on_without_it():
    with pytest.raises(AIRejected) as caught:
        raise AILimitReached("ai_tokens", "month", 1, 1)
    assert caught.value.status_code == 429


def test_the_database_limit_message_becomes_the_same_refusal():
    exc = DatabaseError({"C": "DL001", "M": "limit_reached:projects:total:20:20"})
    refused = limit_from_database_error(exc)
    assert refused.code == "limit_projects"
    assert (refused.details[0]["used"], refused.details[0]["limit"]) == (20, 20)
    garbled = limit_from_database_error(DatabaseError({"C": "DL001", "M": "odd"}))
    assert garbled.status_code == 429


def test_a_reservation_is_just_an_id_and_a_kind():
    one = Reservation(uuid.uuid4(), "report")
    assert one == Reservation(one.event_id, "report")


def test_cancelling_a_call_is_recorded_before_the_cancellation_goes_on():
    """The shield: work after `except CancelledError` still runs to the end."""
    import anyio

    done = []

    async def scenario():
        async def call():
            try:
                await asyncio.sleep(10)
            except anyio.get_cancelled_exc_class():
                with anyio.CancelScope(shield=True):
                    await asyncio.sleep(0.05)
                    done.append("recorded")
                raise

        task = asyncio.create_task(call())
        await asyncio.sleep(0.01)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task

    asyncio.run(scenario())
    assert done == ["recorded"]
