from pydantic import BaseModel


class AIStatus(BaseModel):
    """Whether AI features can be used, without revealing anything about the account."""

    available: bool
    provider: str | None = None
    model: str | None = None
    models: list[str] = []  # in the order they are asked; the next one when one is busy
    # What is asked goes to a free service, where people may read it and models learn from it.
    free_service: bool = False


class AICheck(BaseModel):
    """Result of a real round trip to the provider with a fixed, data-free request."""

    ok: bool
    provider: str
    model: str
    latency_ms: int | None
    input_tokens: int | None
    output_tokens: int | None
