"""The contract every AI provider adapter implements, and the errors it may raise.

Application code depends on this module, never on a vendor's wire format. Adapters turn
whatever the vendor says into these types, so callers handle a handful of failures the same
way for every provider.
"""

from typing import Any, Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class CompletionRequest(BaseModel):
    messages: list[Message] = Field(min_length=1)
    max_output_tokens: int | None = Field(default=None, gt=0)
    # A JSON Schema the answer must follow (structured output). Adapters that cannot
    # enforce one must say so by raising AIBadRequest, not by ignoring it.
    json_schema: dict[str, Any] | None = None
    schema_name: str = Field(default="answer", pattern=r"^[A-Za-z0-9_-]{1,64}$")
    temperature: float | None = Field(default=None, ge=0, le=2)


class TokenUsage(BaseModel):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class CompletionResponse(BaseModel):
    text: str
    provider: str
    model: str
    usage: TokenUsage | None = None
    # The provider's own id for the request, kept for support and cost checks.
    request_id: str | None = None
    latency_ms: int | None = None


class AIProviderError(RuntimeError):
    """Base error. `code` is stable, `message` is safe to show to a user."""

    code = "ai_failed"
    message = "The AI provider could not complete the request."
    retryable = False

    def __init__(self, message: str | None = None, retry_after: float | None = None):
        self.message = message or self.message
        self.retry_after = retry_after
        super().__init__(self.message)


class AIUnavailable(AIProviderError):
    """No provider is configured, or it cannot be reached."""

    code = "ai_unavailable"
    message = "No AI provider is available."
    retryable = True


class AIMisconfigured(AIProviderError):
    """The provider refused the credentials or the model. Only the operator can fix this."""

    code = "ai_misconfigured"
    message = "The AI provider is not set up correctly."


class AIRateLimited(AIProviderError):
    code = "ai_rate_limited"
    message = "The AI provider is busy. Try again shortly."
    retryable = True


class AITimeout(AIProviderError):
    code = "ai_timeout"
    message = "The AI provider took too long to answer."
    retryable = True


class AIBadRequest(AIProviderError):
    code = "ai_bad_request"
    message = "The AI provider did not accept the request."


class AIBadResponse(AIProviderError):
    """The answer was empty, cut off, refused or not in the shape that was asked for."""

    code = "ai_bad_response"
    message = "The AI provider returned an answer that cannot be used."


@runtime_checkable
class AIProvider(Protocol):
    name: str
    model: str | None

    async def complete(self, request: CompletionRequest) -> CompletionResponse: ...
