"""Maps the AI_PROVIDER setting to an adapter. Add new adapters here."""

from collections.abc import Callable

from app.ai.base import AIProvider
from app.ai.disabled import DisabledProvider

_PROVIDERS: dict[str, Callable[[], AIProvider]] = {
    DisabledProvider.name: DisabledProvider,
}


def create_provider(name: str) -> AIProvider:
    try:
        factory = _PROVIDERS[name]
    except KeyError:
        known = ", ".join(sorted(_PROVIDERS))
        raise ValueError(f"Unknown AI_PROVIDER {name!r}. Available: {known}.") from None
    return factory()
