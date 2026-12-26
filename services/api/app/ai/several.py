"""Several models at one host, asked in turn: while one is busy, the next one answers.

A host that is free of charge turns questions away for minutes at a time, and gives every model an
allowance of its own. The person who asks should not notice either. The first model of the list is
the one we trust most; a model that has just refused goes to the end of the line for a while.

A model that does not refuse but is slow is not waited for alone: after `impatient` seconds the next
one is asked as well, and whoever is ready first answers. Only for a host that is free of charge,
because the slower answer is thrown away.

An answer always comes from one model as it is: answers are never mixed or voted on, and every one
goes through the same checks, whoever wrote it.
"""

import asyncio
import logging
import random
import time

from app.ai.base import (
    AIBadRequest,
    AIBadResponse,
    AIMisconfigured,
    AIProvider,
    AIProviderError,
    AIRateLimited,
    AITimeout,
    AIUnavailable,
    CompletionRequest,
    CompletionResponse,
)

logger = logging.getLogger("dataanalix.ai")

# How long a model that refused is asked last, in seconds. It doubles each time, up to the second
# number: a full minute passes soon, a used up day does not.
REST = {
    AIUnavailable: (15, 300),
    AITimeout: (60, 900),
    AIRateLimited: (60, 1800),
    AIBadRequest: (300, 3600),
    AIMisconfigured: (600, 3600),
    AIBadResponse: (0, 0),  # one bad answer says little about the next question
}
AGAIN = (AIUnavailable, AITimeout)  # worth another try within the same question
PAUSES = (1.0, 2.5)  # before the second and the third round
LONGEST = 50.0  # seconds; after this no further model is asked
AT_ONCE = 2  # models asked at the same time, when the first of them is slow


class SeveralModels:
    name = "open_model"

    def __init__(
        self,
        providers: list[AIProvider],
        *,
        impatient: float | None = None,
        clock=time.monotonic,
        sleep=asyncio.sleep,
    ):
        if not providers:
            raise ValueError("at least one model is needed")
        self._providers = providers
        self._impatient = impatient
        self._clock, self._sleep = clock, sleep
        self._until = [0.0] * len(providers)
        self._strikes = [0] * len(providers)

    @property
    def model(self) -> str | None:
        return self._providers[0].model

    @property
    def models(self) -> list[str]:
        return [str(provider.model) for provider in self._providers]

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        started, waiting = self._clock(), self._line()
        said: AIProviderError | None = None
        for pause in (0.0, *PAUSES):
            if pause:
                await self._sleep(pause + random.uniform(0, 0.5))  # noqa: S311
            answer, waiting, said = await self._round(request, waiting, said, started)
            if answer is not None:
                return answer
            if not waiting:
                break
        assert said is not None
        raise said

    async def _round(self, request, line: list[int], said: AIProviderError | None, started: float):
        """Asks everyone in the line once, until somebody answers: the answer, who is worth asking
        again when nobody did, and what went wrong."""
        line, again, asked = list(line), [], {}
        try:
            while line or asked:
                late = said is not None and self._clock() - started > LONGEST
                if late and not asked:
                    raise said
                if line and not late and len(asked) < AT_ONCE:
                    at = line.pop(0)
                    asked[asyncio.ensure_future(self._providers[at].complete(request))] = at
                another = line and not late and len(asked) < AT_ONCE
                ready, _ = await asyncio.wait(
                    asked,
                    timeout=self._impatient if another else None,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in sorted(ready, key=asked.get):
                    at = asked.pop(task)
                    try:
                        answer = task.result()
                    except AIProviderError as exc:
                        self._rest(at, exc)
                        said = _telling(said, exc)
                        if isinstance(exc, AGAIN):
                            again.append(at)
                        continue
                    self._until[at], self._strikes[at] = 0.0, 0
                    for slow in asked.values():
                        self._rest(slow, AITimeout())
                    return answer, [], said
            return None, again, said
        finally:
            for task in asked:
                task.cancel()
            await asyncio.gather(*asked, return_exceptions=True)

    def _line(self) -> list[int]:
        """The models in the order they are asked: those at rest come last, the freshest first."""
        now = self._clock()
        return sorted(range(len(self._providers)), key=lambda at: max(self._until[at] - now, 0))

    def _rest(self, at: int, exc: AIProviderError) -> None:
        first, longest = REST.get(type(exc), (60, 900))
        seconds = max(min(first * 2 ** self._strikes[at], longest), exc.retry_after or 0)
        self._strikes[at] = min(self._strikes[at] + 1, 10)
        self._until[at] = self._clock() + seconds
        logger.warning("AI model %s: %s", self._providers[at].model, exc.code)


def _telling(before: AIProviderError | None, now: AIProviderError) -> AIProviderError:
    """Which failure is told when nobody answered. "Busy" helps a person more than the fault of one
    model that only the operator can mend."""
    if before is None:
        return now
    ours = (AIBadRequest, AIMisconfigured, AIBadResponse)
    return now if isinstance(before, ours) and not isinstance(now, ours) else before
