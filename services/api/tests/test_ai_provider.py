import asyncio

import pytest

from app.ai.base import AIProvider, AIProviderError, CompletionRequest, Message
from app.ai.registry import create_provider


def test_default_provider_satisfies_the_contract():
    assert isinstance(create_provider("none"), AIProvider)


def test_disabled_provider_refuses_instead_of_inventing_output():
    request = CompletionRequest(messages=[Message(role="user", content="hi")])

    with pytest.raises(AIProviderError):
        asyncio.run(create_provider("none").complete(request))
