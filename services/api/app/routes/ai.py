from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.ai.base import CompletionRequest, Message
from app.ai.registry import is_free_service
from app.ai.service import AIService
from app.dependencies import get_database, get_principal
from app.errors import AIRejected
from app.models import Principal
from app.schemas.ai import AICheck, AIStatus
from app.schemas.common import Input

router = APIRouter(prefix="/ai", tags=["ai"])
Caller = Annotated[Principal, Depends(get_principal)]

# The check sends this and nothing from the user or their data.
_CHECK = CompletionRequest(
    messages=[
        Message(role="system", content="You are a connection check. Answer only with JSON."),
        Message(role="user", content='Return {"ok": true}.'),
    ],
    max_output_tokens=50,
    json_schema={
        "type": "object",
        "properties": {"ok": {"type": "boolean"}},
        "required": ["ok"],
        "additionalProperties": False,
    },
    schema_name="connection_check",
    temperature=0,
)


class CheckRequest(Input):
    workspace_id: UUID


def service(request: Request) -> AIService:
    return request.app.state.ai


@router.get("/status", response_model=AIStatus, operation_id="getAIStatus")
def get_status(request: Request, _: Caller):
    """Whether an AI provider is configured. Needs sign-in; shows no key or account data."""
    ai = service(request)
    if not ai.available:
        return AIStatus(available=False)
    model = ai.provider.model
    return AIStatus(
        available=True,
        provider=ai.provider.name,
        model=model,
        models=getattr(ai.provider, "models", None) or ([model] if model else []),
        free_service=ai.provider.name == "open_model"
        and is_free_service(request.app.state.settings),
    )


@router.post("/check", response_model=AICheck, operation_id="checkAIConnection")
async def check_connection(body: CheckRequest, request: Request, principal: Caller):
    """Makes one real call to the provider to prove the connection works. Recorded as usage."""
    get_database(request)
    ai = service(request)
    answer = await ai.complete(principal, body.workspace_id, "connection_check", _CHECK)
    if '"ok"' not in answer.text:
        raise AIRejected("ai_bad_response")
    usage = answer.usage
    return AICheck(
        ok=True,
        provider=answer.provider,
        model=answer.model,
        latency_ms=answer.latency_ms,
        input_tokens=usage.input_tokens if usage else None,
        output_tokens=usage.output_tokens if usage else None,
    )
