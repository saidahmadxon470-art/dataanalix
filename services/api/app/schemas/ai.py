from pydantic import BaseModel


class AIStatus(BaseModel):
    """Whether AI features can be used, without revealing anything about the account."""

    available: bool
    provider: str | None = None
    model: str | None = None


class AICheck(BaseModel):
    """Result of a real round trip to the provider with a fixed, data-free request."""

    ok: bool
    provider: str
    model: str
    latency_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
