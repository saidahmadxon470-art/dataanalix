from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, StringConstraints

from app.schemas.common import Input

Message = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class FeedbackIn(Input):
    category: Literal[
        "onboarding",
        "usability",
        "accuracy",
        "missing_feature",
        "reliability",
        "problem",
        "other",
    ]
    message: Message
    may_contact: bool = False


class FeedbackSent(BaseModel):
    id: UUID
