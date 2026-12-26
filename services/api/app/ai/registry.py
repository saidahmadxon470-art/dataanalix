"""Maps the AI_PROVIDER setting to an adapter. Add new adapters here."""

from collections.abc import Callable
from urllib.parse import urlsplit

from app.ai.base import AIProvider
from app.ai.disabled import DisabledProvider
from app.ai.open_model import OpenModelProvider
from app.ai.openai import OpenAIProvider
from app.config import Settings

# Google offers Gemma free of charge only, and what is sent to a free service people may read and
# models learn from. The exam goes there with invented tables, the product never.
FREE_OF_CHARGE = "generativelanguage.googleapis.com"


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


def _open_model(settings: Settings) -> AIProvider:
    needed = ("open_model_base_url", "open_model_api_key", "open_model_name")
    missing = [name.upper() for name in needed if not getattr(settings, name)]
    if missing:
        raise ValueError(f"AI_PROVIDER=open_model also needs {', '.join(missing)}.")
    if urlsplit(settings.open_model_base_url).hostname == FREE_OF_CHARGE:
        raise ValueError(
            "OPEN_MODEL_BASE_URL is a free service, where people may read what is sent and models"
            " learn from it. It is for the exam only (docs/ml-lab.md)."
        )
    return OpenModelProvider(
        api_key=settings.open_model_api_key.get_secret_value(),
        model=settings.open_model_name,
        base_url=settings.open_model_base_url,
        reasoning=settings.open_model_reasoning,
        timeout=settings.ai_timeout_seconds,
        max_retries=settings.ai_max_retries,
    )


_PROVIDERS: dict[str, Callable[[Settings], AIProvider]] = {
    DisabledProvider.name: lambda settings: DisabledProvider(),
    OpenAIProvider.name: _openai,
    OpenModelProvider.name: _open_model,
}


def create_provider(name: str, settings: Settings | None = None) -> AIProvider:
    try:
        factory = _PROVIDERS[name]
    except KeyError:
        known = ", ".join(sorted(_PROVIDERS))
        raise ValueError(f"Unknown AI_PROVIDER {name!r}. Available: {known}.") from None
    return factory(settings or Settings(_env_file=None, ai_provider=name))
