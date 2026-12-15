"""Maps the AI_PROVIDER setting to an adapter. Add new adapters here."""

from collections.abc import Callable

from app.ai.base import AIProvider
from app.ai.disabled import DisabledProvider
from app.ai.openai import OpenAIProvider
from app.config import Settings


def _openai(settings: Settings) -> AIProvider:
    if settings.openai_api_key is None or not settings.openai_model:
        # Names the settings, never a value.
        raise ValueError("AI_PROVIDER=openai needs OPENAI_API_KEY and OPENAI_MODEL.")
    return OpenAIProvider(
        api_key=settings.openai_api_key.get_secret_value(),
        model=settings.openai_model,
        base_url=settings.openai_base_url,
        timeout=settings.ai_timeout_seconds,
        max_retries=settings.ai_max_retries,
    )


_PROVIDERS: dict[str, Callable[[Settings], AIProvider]] = {
    DisabledProvider.name: lambda settings: DisabledProvider(),
    OpenAIProvider.name: _openai,
}


def create_provider(name: str, settings: Settings | None = None) -> AIProvider:
    try:
        factory = _PROVIDERS[name]
    except KeyError:
        known = ", ".join(sorted(_PROVIDERS))
        raise ValueError(f"Unknown AI_PROVIDER {name!r}. Available: {known}.") from None
    return factory(settings or Settings(_env_file=None, ai_provider=name))
