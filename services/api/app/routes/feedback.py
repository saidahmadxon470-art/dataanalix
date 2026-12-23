"""Voluntary feedback from a signed-in user; read in the database (docs/beta.md)."""

from fastapi import APIRouter
from pg8000.exceptions import DatabaseError

from app.dependencies import DbSession
from app.errors import RateLimited, sqlstate
from app.schemas.feedback import FeedbackIn, FeedbackSent

router = APIRouter(tags=["feedback"])

# Raised by the database's own daily maximum (supabase/migrations/20261227000001_beta.sql).
DAILY_LIMIT_SQLSTATE = "DA420"


@router.post("/feedback", response_model=FeedbackSent, status_code=201, operation_id="sendFeedback")
def send_feedback(data: FeedbackIn, db: DbSession):
    try:
        return db.one(
            "insert into public.feedback (category, message, may_contact)"
            " values (:category, :message, :may_contact) returning id",
            **data.model_dump(),
        )
    except DatabaseError as error:
        if sqlstate(error) == DAILY_LIMIT_SQLSTATE:
            raise RateLimited() from error
        raise
