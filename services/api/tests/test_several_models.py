"""Several models at one host: whoever is free answers, and nobody waits for one that is busy."""

import asyncio

import pytest

from app.ai.base import (
    AIBadRequest,
    AIBadResponse,
    AIMisconfigured,
    AIProvider,
    AIRateLimited,
    AITimeout,
    AIUnavailable,
    CompletionRequest,
    CompletionResponse,
    Message,
)
from app.ai.several import LONGEST, PAUSES, SeveralModels

QUESTION = CompletionRequest(messages=[Message(role="user", content="hi")])


class Clock:
    now = 1000.0

    def __call__(self):
        return self.now

    async def sleep(self, seconds):
        self.now += seconds


class Model:
    name = "open_model"

    def __init__(self, model, *errors, clock=None, takes=0.0):
        self.model, self.errors, self.asked = model, list(errors), 0
        self.clock, self.takes = clock, takes

    async def complete(self, request):
        self.asked += 1
        if self.clock:
            self.clock.now += self.takes
        if self.errors:
            raise self.errors.pop(0)
        return CompletionResponse(text="x", provider=self.name, model=self.model)


def several(*models, clock=None):
    clock = clock or Clock()
    return SeveralModels(list(models), clock=clock, sleep=clock.sleep), clock


def ask(chain):
    return asyncio.run(chain.complete(QUESTION)).model


def test_the_first_model_answers_while_it_can():
    first, second = Model("a"), Model("b")
    chain, _ = several(first, second)
    assert isinstance(chain, AIProvider) and (chain.model, chain.models) == ("a", ["a", "b"])
    assert [ask(chain), ask(chain)] == ["a", "a"]
    assert (first.asked, second.asked) == (2, 0)


@pytest.mark.parametrize(
    "error", [AIUnavailable(), AIRateLimited(), AITimeout(), AIBadResponse(), AIBadRequest(),
              AIMisconfigured()],
)  # fmt: skip
def test_the_next_one_answers_when_the_first_cannot(error):
    chain, clock = several(Model("a", error), Model("b"))
    began = clock.now
    assert ask(chain) == "b" and clock.now == began  # at once


def test_a_model_that_refused_is_asked_last_for_a_while_and_then_first_again():
    first = Model("a", AIRateLimited(), AIRateLimited())
    chain, clock = several(first, Model("b"))
    assert [ask(chain), ask(chain)] == ["b", "b"]
    assert first.asked == 1  # not asked a second time while it rests
    clock.now += 61
    assert ask(chain) == "b" and first.asked == 2
    clock.now += 61  # the second refusal in a row rests it for longer
    assert ask(chain) == "b" and first.asked == 2
    clock.now += 60
    assert ask(chain) == "a"


def test_the_host_may_say_how_long_to_wait():
    first = Model("a", AIRateLimited(retry_after=500))
    chain, clock = several(first, Model("b"))
    assert ask(chain) == "b"
    clock.now += 400
    assert ask(chain) == "b"
    clock.now += 101
    assert ask(chain) == "a"


def test_when_all_are_busy_they_are_asked_again_in_a_moment():
    first, second = Model("a", AIUnavailable()), Model("b", AIUnavailable())
    chain, clock = several(first, second)
    began = clock.now
    assert ask(chain) == "a" and PAUSES[0] <= clock.now - began <= PAUSES[0] + 0.5


def test_nobody_answers_and_the_most_useful_reason_is_told():
    busy = [AIUnavailable() for _ in range(3)]
    full, wrong = Model("a", *[AIMisconfigured()] * 3), Model("b", *busy)
    chain, _ = several(full, wrong)
    with pytest.raises(AIUnavailable):
        ask(chain)
    assert full.asked == 1 and wrong.asked == 3  # what only the operator can mend is not repeated


def test_a_question_does_not_wait_forever():
    clock = Clock()
    slow = [Model(str(n), *[AITimeout()] * 9, clock=clock, takes=20) for n in range(6)]
    chain, _ = several(*slow, clock=clock)
    began = clock.now
    with pytest.raises(AITimeout):
        ask(chain)
    assert clock.now - began <= LONGEST + 20


def test_an_error_that_is_not_the_hosts_is_not_hidden():
    class Broken(Model):
        async def complete(self, request):
            raise RuntimeError("a mistake of ours")

    chain, _ = several(Broken("a"), Model("b"))
    with pytest.raises(RuntimeError):
        ask(chain)
    with pytest.raises(ValueError):
        SeveralModels([])
