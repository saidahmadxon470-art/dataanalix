from app.ai.base import AIUnavailable, CompletionRequest, CompletionResponse


class DisabledProvider:
    """Default provider: makes no network calls and fails loudly instead of inventing output."""

    name = "none"
    model = None

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        raise AIUnavailable("No AI provider is configured (AI_PROVIDER=none).")
