"""Experimental model adapters. Never registered in the application (`app.ai.registry`): the
production provider stays what it was. Both implement the application's `AIProvider` protocol, so
the Phase 18 evaluation runs them unchanged."""

import asyncio
import hashlib
import json
import time
from pathlib import Path

import httpx2

from app.ai.base import (
    AIBadResponse,
    AITimeout,
    AIUnavailable,
    CompletionRequest,
    CompletionResponse,
    TokenUsage,
)


class OpenAICompatible:
    """A local server speaking /v1/chat/completions (llama.cpp, vLLM, Ollama).

    Only this computer (or the notebook itself) by default: evaluation prompts stay local."""

    def __init__(
        self,
        model: str,
        base_url: str = "http://127.0.0.1:8089/v1",
        *,
        name: str = "llama.cpp",
        constrain: bool = True,
        timeout: float = 600,
        allow_remote: bool = False,
        cache: Path | None = None,
        cache_key: str = "",
    ):
        host = httpx2.URL(base_url).host
        if host not in ("127.0.0.1", "localhost", "::1") and not allow_remote:
            raise ValueError("Experiment servers must be local (or pass allow_remote)")
        self.name, self.model = name, model
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._constrain, self._timeout = constrain, timeout
        # Every answer is written as it arrives, so a run that was cut short (sleep, a stopped
        # Docker) repeats without asking the model again. `cache_key` names what answered:
        # model file, runtime and settings.
        self._cache, self._cache_key = cache, cache_key
        self.timings: list[dict] = []

    def _stored(self, body: dict) -> Path | None:
        if self._cache is None:
            return None
        text = json.dumps([self._cache_key, body], sort_keys=True)
        return self._cache / f"{hashlib.sha256(text.encode()).hexdigest()}.json"

    async def _post(self, body: dict) -> tuple[dict, int, bool]:
        """The server's answer, how long it took and whether it came from the cache."""
        stored = self._stored(body)
        if stored and stored.is_file():
            kept = json.loads(stored.read_text(encoding="utf-8"))
            return kept["data"], kept["ms"], True
        started = time.perf_counter()
        try:
            async with httpx2.AsyncClient(timeout=self._timeout, trust_env=False) as client:
                response = await client.post(self._url, json=body)
        except httpx2.TimeoutException:
            raise AITimeout() from None
        except httpx2.HTTPError:
            raise AIUnavailable() from None
        if response.status_code != 200:
            raise AIUnavailable()
        data, elapsed = response.json(), round((time.perf_counter() - started) * 1000)
        if stored:
            stored.parent.mkdir(parents=True, exist_ok=True)
            partial = stored.with_suffix(".part")
            partial.write_text(json.dumps({"data": data, "ms": elapsed}), encoding="utf-8")
            partial.replace(stored)  # never leaves half a file behind
        return data, elapsed, False

    def body(self, request: CompletionRequest) -> dict:
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": request.temperature or 0,
            "max_tokens": request.max_output_tokens or 900,
            "seed": 0,
        }
        if request.json_schema is None:
            return body
        if self._constrain:
            body["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": request.schema_name, "schema": request.json_schema},
            }
        else:  # measures whether the model produces the shape by itself
            schema = json.dumps(request.json_schema)
            messages[0]["content"] += f"\nAnswer with one JSON object matching: {schema}"
        return body

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        data, elapsed, cached = await self._post(self.body(request))
        choice = data["choices"][0]
        usage = data.get("usage") or {}
        timing = data.get("timings") or {}
        self.timings.append(
            {
                "schema": request.schema_name,
                "ms": elapsed,
                "cached": cached,
                "prompt_tokens": usage.get("prompt_tokens"),
                "output_tokens": usage.get("completion_tokens"),
                "output_tokens_per_second": timing.get("predicted_per_second"),
                "finish": choice.get("finish_reason"),
                "valid_json": _is_object(choice["message"]["content"]),
                # kept to see why a case failed: the questions and data are synthetic
                "answer": (choice["message"]["content"] or "")[:4000],
            }
        )
        if not _is_object(choice["message"]["content"]):
            raise AIBadResponse()
        return CompletionResponse(
            text=choice["message"]["content"],
            provider=self.name,
            model=self.model,
            usage=TokenUsage(
                input_tokens=usage.get("prompt_tokens") or 0,
                output_tokens=usage.get("completion_tokens") or 0,
            ),
            latency_ms=elapsed,
        )


def _is_object(text: str | None) -> bool:
    try:
        return isinstance(json.loads(text or ""), dict)
    except ValueError:
        return False


class Transformers:
    """A Hugging Face model in this process: for a Colab or Kaggle GPU. `peft_adapter` loads a
    LoRA adapter on top, so base and adapted model run through the same code."""

    name = "transformers"

    def __init__(self, repo: str, revision: str, peft_adapter: str | None = None):
        import torch  # only in the notebook: not a dependency of the product
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self._torch = torch
        self.model = f"{repo}@{revision[:8]}" + (f"+{peft_adapter}" if peft_adapter else "")
        self._tokenizer = AutoTokenizer.from_pretrained(repo, revision=revision)
        self._model = AutoModelForCausalLM.from_pretrained(
            repo, revision=revision, torch_dtype="auto", device_map="auto"
        )
        if peft_adapter:
            from peft import PeftModel

            self._model = PeftModel.from_pretrained(self._model, peft_adapter)
        self.timings: list[dict] = []

    def _generate(self, request: CompletionRequest) -> CompletionResponse:
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        if request.json_schema is not None:
            messages[0]["content"] += (
                f"\nAnswer with one JSON object matching: {json.dumps(request.json_schema)}"
            )
        inputs = self._tokenizer.apply_chat_template(
            messages, add_generation_prompt=True, return_tensors="pt", return_dict=True
        ).to(self._model.device)
        started = time.perf_counter()
        output = self._model.generate(
            **inputs, max_new_tokens=request.max_output_tokens or 900, do_sample=False
        )
        elapsed = time.perf_counter() - started
        new = output[0][inputs["input_ids"].shape[1] :]
        text = self._tokenizer.decode(new, skip_special_tokens=True).strip()
        text = text.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        self.timings.append(
            {
                "schema": request.schema_name,
                "ms": round(elapsed * 1000),
                "prompt_tokens": int(inputs["input_ids"].shape[1]),
                "output_tokens": len(new),
                "output_tokens_per_second": len(new) / elapsed if elapsed else None,
                "valid_json": _is_object(text),
                "answer": text[:4000],
            }
        )
        if not _is_object(text):
            raise AIBadResponse()
        return CompletionResponse(
            text=text,
            provider=self.name,
            model=self.model,
            usage=TokenUsage(
                input_tokens=int(inputs["input_ids"].shape[1]), output_tokens=len(new)
            ),
            latency_ms=round(elapsed * 1000),
        )

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        return await asyncio.to_thread(self._generate, request)
