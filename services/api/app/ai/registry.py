"""Maps the AI_PROVIDER setting to an adapter. Add new adapters here."""

import re
from collections.abc import Callable
from urllib.parse import urlsplit

from app.ai.base import AIProvider
from app.ai.disabled import DisabledProvider
from app.ai.open_model import OpenModelProvider
from app.ai.openai import OpenAIProvider
from app.ai.several import SeveralModels
from app.config import Settings

# What is sent to a free service people may read, and models learn from it. The exam goes there with
# invented tables. A site goes there only when its owner says so for themselves
# (OPEN_MODEL_FREE_OF_CHARGE): never one that serves other people.
FREE_OF_CHARGE = "generativelanguage.googleapis.com"
# One model that is stuck must not use up the time of those after it.
SECONDS_BEFORE_THE_NEXT = 20.0
# Where answers cost nothing, nobody waits for a slow model alone: the next one is asked as well.
IMPATIENT = 5.0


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
    if is_free_service(settings) and (
        not settings.open_model_free_of_charge or settings.app_env == "production"
    ):
        raise ValueError(
            "OPEN_MODEL_BASE_URL is a free service, where people may read what is sent and models"
            " learn from it. It is for the exam (docs/ml-lab.md), and for a site that its owner"
            " alone uses, with OPEN_MODEL_FREE_OF_CHARGE=true (docs/ai.md)."
        )
    models = _models(settings.open_model_name)
    adapters = [
        OpenModelProvider(
            api_key=settings.open_model_api_key.get_secret_value(),
            model=model,
            base_url=settings.open_model_base_url,
            reasoning=effort or settings.open_model_reasoning,
            timeout=min(settings.ai_timeout_seconds, SECONDS_BEFORE_THE_NEXT)
            if len(models) > 1
            else settings.ai_timeout_seconds,
            max_retries=0 if len(models) > 1 else settings.ai_max_retries,
        )
        for model, effort in models
    ]
    if len(adapters) == 1:
        return adapters[0]
    return SeveralModels(adapters, impatient=IMPATIENT if is_free_service(settings) else None)


def is_free_service(settings: Settings) -> bool:
    return bool(settings.open_model_base_url) and (
        urlsplit(settings.open_model_base_url).hostname == FREE_OF_CHARGE
    )


def _models(names: str) -> list[tuple[str, str | None]]:
    """ "first,second@low": the models in the order they are asked, each with how much it may think
    if that is not what OPEN_MODEL_REASONING says."""
    found = []
    for name in filter(None, (part.strip() for part in names.split(","))):
        model, _, effort = name.partition("@")
        if effort and not re.fullmatch(r"[a-z]{1,20}", effort):
            raise ValueError("OPEN_MODEL_NAME: what follows @ must be one word, as in name@low.")
        found.append((model, effort or None))
    if not found:
        raise ValueError("OPEN_MODEL_NAME names no model.")
    return found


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
