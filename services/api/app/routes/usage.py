"""What a user has used and what their limits are; and the few things an administrator may do.

Administrators are the people in `knowledge_admins` (one list for now). Every change needs a
reason and is written to `limit_changes` by the database function that makes it.
"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from app.dependencies import get_database, get_meter, get_principal
from app.errors import Forbidden
from app.models import Principal
from app.schemas.usage import (
    LimitChange,
    LimitChangeRecord,
    Metric,
    Period,
    PlanOut,
    Reason,
    Usage,
)

router = APIRouter(tags=["usage"])
Caller = Annotated[Principal, Depends(get_principal)]


@router.get("/usage", response_model=Usage, operation_id="getUsage")
def my_usage(request: Request, principal: Caller):
    """Your own usage this day and month, your limits, and what is left of them."""
    return get_meter(request).overview(principal)


def _admin(request: Request, principal: Principal):
    """The database function checks again; this only gives a clean refusal."""
    with get_database(request).session(principal) as db:
        if not db.one("select public.is_usage_admin() as ok")["ok"]:
            raise Forbidden()


@router.get("/admin/usage/users/{user_id}", response_model=Usage, operation_id="getUserUsage")
def user_usage(user_id: UUID, request: Request, principal: Caller):
    _admin(request, principal)
    return get_meter(request).overview(principal, user_id)


@router.get("/admin/usage/plans", response_model=list[PlanOut], operation_id="listPlans")
def plans(request: Request, principal: Caller):
    _admin(request, principal)
    with get_database(request).session(principal) as db, db.writer():
        return db.one("select public.usage_admin_plans() as p")["p"]


@router.get(
    "/admin/usage/changes", response_model=list[LimitChangeRecord], operation_id="listLimitChanges"
)
def changes(request: Request, principal: Caller, limit: Annotated[int, Query(ge=1, le=200)] = 50):
    _admin(request, principal)
    with get_database(request).session(principal) as db, db.writer():
        return db.one("select public.usage_admin_changes(:n) as c", n=limit)["c"]


@router.put("/admin/usage/plans/{plan_id}/limits", status_code=204, operation_id="setPlanLimit")
def set_plan_limit(plan_id: str, body: LimitChange, request: Request, principal: Caller):
    _admin(request, principal)
    with get_database(request).session(principal) as db, db.writer():
        db.all(
            "select public.usage_admin_set_plan_limit(:plan, :metric, :period, :value, :reason)",
            plan=plan_id,
            metric=body.metric,
            period=body.period,
            value=body.limit,
            reason=body.reason,
        )
    return Response(status_code=204)


@router.put("/admin/usage/users/{user_id}/limits", status_code=204, operation_id="setUserLimit")
def set_user_limit(user_id: UUID, body: LimitChange, request: Request, principal: Caller):
    _admin(request, principal)
    with get_database(request).session(principal) as db, db.writer():
        db.all(
            "select public.usage_admin_set_user_limit(:user, :metric, :period, :value, :reason)",
            user=user_id,
            metric=body.metric,
            period=body.period,
            value=body.limit,
            reason=body.reason,
        )
    return Response(status_code=204)


@router.delete(
    "/admin/usage/users/{user_id}/limits/{metric}/{period}",
    status_code=204,
    operation_id="clearUserLimit",
)
def clear_user_limit(
    user_id: UUID,
    metric: Metric,
    period: Period,
    request: Request,
    principal: Caller,
    reason: Annotated[Reason, Query()],
):
    """Removes a user's override, so their plan's limit applies again."""
    _admin(request, principal)
    with get_database(request).session(principal) as db, db.writer():
        db.all(
            "select public.usage_admin_clear_user_limit(:user, :metric, :period, :reason)",
            user=user_id,
            metric=metric,
            period=period,
            reason=reason,
        )
    return Response(status_code=204)


__all__ = ["router"]
