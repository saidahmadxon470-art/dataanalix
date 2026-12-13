from app.ai.base import AIProviderError, CompletionRequest, CompletionResponse


class DisabledProvider:
    """Default provider: makes no network calls and fails loudly instead of inventing output."""

    name = "none"

    async def complete(self, request: CompletionRequest) -> CompletionResponse:
        raise AIProviderError("No AI provider is configured (AI_PROVIDER=none).")
