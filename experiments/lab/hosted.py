"""The exam of an open model at a host that is free of charge.

The product's own adapter asks, unchanged, so what is measured is what a customer would get. Only
the connection under it is made for an exam: it keeps every answer on disk, stays within the
host's limits and waits while the host is busy, because a busy host is not a mistake of the model.
A run that had to stop goes on from there when the same command is given again.

Nothing but the invented cases of `services/api/evaluation` is sent. The key is read from `.env`
under a name that the product does not know, so a free key can never serve a customer. A host that
costs money is measured with `python -m app.evaluation run --real`, which asks about the cost."""

import asyncio
import hashlib
import json
import os
import re
import threading
import time
from collections import Counter
from pathlib import Path

import httpx2
from dotenv import dotenv_values

from app.ai.base import CompletionRequest, CompletionResponse
from app.ai.open_model import OpenModelProvider

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"
# Seconds between tries, unless the host asks for more: a quarter of an hour together. A free host
# is busy for minutes at a time (on 2026-12-25 it refused 823 times and answered 314).
WAITS = (5, 10, 10, 15, 15, 20, 20, 30, 30, 30, 60, 60, 60, 60, 120, 120, 240)
LONGEST_WAIT = 600  # a host that asks for more than this is asked again another time
TIMEOUT = 120  # longer than the product waits; the results count the answers it would have lost


def key(name: str) -> str:
    value = os.environ.get(name) or dotenv_values(ENV_FILE).get(name)
    if not value:
        raise SystemExit(f"{name} is not set in .env. How to get a free key: docs/ml-lab.md")
    return value.strip()


def refusal(response: httpx2.Response) -> tuple[str, float, bool]:
    """What the host said, how many seconds it asks to wait, and whether waiting helps."""
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, list) and body:  # Google answers with a list that holds one error
        body = body[0]
    error = body.get("error") if isinstance(body, dict) else None
    error = error if isinstance(error, dict) else {}
    details = json.dumps(error.get("details") or [])
    limits = re.findall(r'"quota(?:Id|Value)": "([^"]+)"', details)  # which one, and how much
    asked = re.search(r'"retryDelay": "([\d.]+)s"', details)
    header = re.fullmatch(r"\d+", response.headers.get("retry-after", ""))
    wait = float(asked[1] if asked else header[0] if header else 0)
    status = response.status_code
    told = (status, error.get("status"), *limits, error.get("message"))
    said = " ".join(str(x) for x in told if x)
    if "PerDay" in details or error.get("code") == "quota_exceeded":
        return f"{said} (the allowance of this day is used up)", wait, False
    if status in (401, 403):
        said += " (is the key right? A new one works after about a minute)"
    return said, wait, (status in (408, 409, 429) or status >= 500) and wait <= LONGEST_WAIT


class Minute:
    """What was sent in the last sixty seconds by everybody who asks at the same time: together
    they stay within the host's limits. A question that a busy host refused counts as well: Google
    counts its tokens."""

    def __init__(self, per_minute: dict, clock=time.monotonic):
        self._requests, self._tokens = per_minute["requests"], per_minute["tokens"]
        self._clock, self._lock = clock, threading.Lock()
        self._sent: list[list] = []  # when, and how many tokens
        self._tokens_per_byte = 1 / 3  # a careful guess, until the host has counted one question

    def enter(self, size: int) -> tuple[list | None, float]:
        """A place for a question of so many bytes, or how many seconds to wait before asking for
        one again."""
        with self._lock:
            now, tokens = self._clock(), round(size * self._tokens_per_byte)
            self._sent = [place for place in self._sent if now - place[0] < 60]
            used = sum(n for _, n in self._sent)
            if not self._sent or (
                len(self._sent) < self._requests and used + tokens <= self._tokens
            ):
                self._sent.append([now, tokens])
                return self._sent[-1], 0
            return None, 60 - (now - self._sent[0][0]) + 0.1

    def count(self, place: list, size: int, tokens: int) -> None:
        """What the host counted for a question. The next ones are estimated from it."""
        with self._lock:
            place[1], self._tokens_per_byte = tokens, tokens / size


class Patient(httpx2.AsyncBaseTransport):
    """A connection that keeps answers, keeps to the limits and tries again."""

    def __init__(
        self, minute: Minute, cache: Path | None, *, wire=None, sleep=asyncio.sleep,
        clock=time.monotonic,
    ):  # fmt: skip
        self._minute, self._cache, self._wire = minute, cache, wire
        self._sleep, self._clock = sleep, clock
        self._unanswered = False  # the question before this one got no answer at all
        self.calls: list[dict] = []
        self.refusals: Counter[str] = Counter()

    async def handle_async_request(self, request: httpx2.Request) -> httpx2.Response:
        body = await request.aread()
        name = hashlib.sha256(str(request.url).encode() + b"\n" + body).hexdigest()
        kept = self._cache / f"{name}.json" if self._cache else None
        if kept and kept.is_file():
            answer = json.loads(kept.read_text(encoding="utf-8")) | {"cached": True}
        else:
            answer = await self._ask(request, len(body)) | {"cached": False}
            if kept:
                kept.parent.mkdir(parents=True, exist_ok=True)
                partial = kept.with_suffix(".part")
                partial.write_text(json.dumps(answer), encoding="utf-8")
                partial.replace(kept)  # never leaves half a file behind
        self._note(answer)
        return httpx2.Response(200, json=answer["data"])

    async def _ask(self, request: httpx2.Request, size: int) -> dict:
        waits, silent = iter(WAITS), 0
        while True:
            place = await self._turn(size)
            started = self._clock()
            try:
                response = await self._send(request)
                if response.status_code == 200:
                    data = response.json()
                    ms = round((self._clock() - started) * 1000)
                    if tokens := (data.get("usage") or {}).get("prompt_tokens"):
                        self._minute.count(place, size, tokens)
                    self._unanswered = False
                    return {"data": data, "ms": ms}
                said, asked, helps = refusal(response)
            except (httpx2.TransportError, ValueError, AttributeError) as exc:
                # No connection, or no JSON. If nothing has worked yet, nothing may be there.
                silent += 1
                said, asked, helps = type(exc).__name__, 0, bool(self.calls) or silent <= 3
            secret = request.headers["authorization"].removeprefix("Bearer ")
            said = said.replace(secret, "***")[:600]
            self.refusals[said.split(" ", 1)[0]] += 1
            wait = next(waits, None) if helps else None
            if wait is None:
                self._give_up(said, helps)
            print(f"  waiting {max(wait, asked):.0f} s: {said[:160]}", flush=True)
            await self._sleep(max(wait, asked))

    def _give_up(self, said: str, helps: bool) -> None:
        """One question that the host cannot answer is left out: its case ends as an error, not as
        a mistake, and is asked again next time. A host that does not answer ends the run."""
        if helps and self.calls and not self._unanswered:
            self._unanswered = True
            print(f"  this question is left without an answer: {said[:160]}", flush=True)
            raise httpx2.ReadError("no answer")
        kept = "kept: the same command goes on from there" if self._cache else "not kept"
        raise SystemExit(
            f"The host does not answer: {said}\n{len(self.calls)} answers were read so far and"
            f" are {kept}."
        )

    async def _send(self, request: httpx2.Request) -> httpx2.Response:
        if self._wire is not None:
            return await self._wire.handle_async_request(request)
        async with httpx2.AsyncHTTPTransport() as wire:  # a new one each time, like the product
            response = await wire.handle_async_request(request)
            await response.aread()
            return response

    async def _turn(self, size: int) -> list:
        """Waits until one more question fits into the last sixty seconds."""
        while True:
            place, wait = self._minute.enter(size)
            if place:
                return place
            await self._sleep(wait)

    def _note(self, answer: dict) -> None:
        data, ms = answer["data"], answer["ms"]
        choice = (data.get("choices") or [{}])[0]
        usage = data.get("usage") or {}
        written = usage.get("completion_tokens")
        speed = round(written * 1000 / ms, 1) if written and ms else None
        self.calls.append(
            {
                "ms": ms,
                "cached": answer["cached"],
                "prompt_tokens": usage.get("prompt_tokens"),
                "output_tokens": written,
                "output_tokens_per_second": speed,
                "finish": choice.get("finish_reason"),
                # as it came, thoughts included: the questions and the tables are invented
                "answer": str((choice.get("message") or {}).get("content") or "")[:6000],
            }
        )
        if len(self.calls) % 10 == 0:
            print(f"  {len(self.calls)} answers", flush=True)


class Hosted(OpenModelProvider):
    """The product's adapter over a patient connection. Several that ask at the same time are
    given one `minute`."""

    def __init__(
        self, pin: dict, api_key: str, *, cache=None, force_schema=True, minute=None, **connection
    ):
        self.exam = Patient(minute or Minute(pin["per_minute"]), cache, **connection)
        super().__init__(
            api_key, pin["model"], pin["base_url"], reasoning=pin.get("reasoning"),
            force_schema=force_schema, timeout=TIMEOUT, max_retries=0,
            client=httpx2.AsyncClient(transport=self.exam),
        )  # fmt: skip

    @property
    def timings(self) -> list[dict]:
        return self.exam.calls

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        before, usable = len(self.timings), False
        try:
            answer = await super().complete(request)
            usable = True
            return answer
        finally:
            for call in self.timings[before:]:  # none, when the host gave no answer
                call |= {"schema": request.schema_name, "valid_json": usable}
