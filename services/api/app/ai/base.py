"""The contract every AI provider adapter implements."""

from typing import Literal, Protocol, runtime_checkable

from pydantic import BaseModel, Field


class Message(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class CompletionRequest(BaseModel):
    messages: list[Message] = Field(min_length=1)
    max_output_tokens: int | None = Field(default=None, gt=0)


class TokenUsage(BaseModel):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)


class CompletionResponse(BaseModel):
    text: str
    provider: str
    model: str
    usage: TokenUsage | None = None


class AIProviderError(RuntimeError):
    """Base error. Adapters translate vendor exceptions into this."""


@runtime_checkable
class AIProvider(Protocol):
    name: str

    async def complete(self, request: CompletionRequest) -> CompletionResponse: ...
