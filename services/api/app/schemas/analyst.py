from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.common import Input
from app.schemas.verification import Status, Verification

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class StartConversation(Input):
    dataset_id: UUID = Field(description="An original or a cleaned version: each is a dataset")
    sheet: int = Field(default=0, ge=0, le=49)
    question: Question
    review: bool = Field(
        default=False, description="Show the plan first and calculate only after confirmation"
    )


class AskQuestion(Input):
    question: Question
    review: bool = Field(
        default=False, description="Show the plan first and calculate only after confirmation"
    )


class AnswerDataset(BaseModel):
    id: UUID
    name: str
    version: Literal["original", "cleaned"]
    sheet: int


class PlanStep(BaseModel):
    n: int
    kind: str
    title: str
    why: str = ""
    operation: str | None = Field(default=None, description="The engine operation, or 'profile'")
    expected_output: str | None = None
    columns: list[str] = []
    parameters: dict[str, Any] = {}
    filters: list[dict[str, Any]] = []
    issues: list[str] = Field(default=[], description="Why the step cannot run; empty if it can")


class PlanCheck(BaseModel):
    check: str
    ok: bool


class AnalysisPlan(BaseModel):
    """What the AI understood and will calculate. Made and checked before any calculation."""

    version: int
    status: Literal["ready", "needs_clarification", "unsupported"]
    question: str
    objective: str
    dataset: AnswerDataset
    columns: list[str]
    steps: list[PlanStep]
    validation: list[PlanCheck]
    assumptions: list[str]
    limitations: list[str]
    needs_confirmation: bool
    confirmation_reason: Literal["requested", "many_steps", "partial"] | None = None
    state: Literal["awaiting", "run", "skipped"] | None = Field(
        default=None, description="Only for a plan that waited for confirmation"
    )


class AnswerStep(BaseModel):
    kind: str
    title: str
    operation: str | None = None
    status: Literal["succeeded", "failed"]
    why: str = ""
    empty: bool = Field(default=False, description="No row matched: no data, not a result of 0")
    error_code: str | None = None
    columns: list[str] = []
    request: dict[str, Any] | None = None
    run_id: UUID | None = Field(default=None, description="The entry in the analysis history")
    result: dict[str, Any] | None = Field(
        default=None, description="Calculated by the analytics engine, never by the model"
    )
    verification: Verification | None = Field(
        default=None,
        description="Checked again by a separate verifier; none for answers made before it",
    )


class GuidanceSource(BaseModel):
    key: str
    entry_id: UUID
    version_id: UUID
    version_no: int
    title: str
    language: Literal["en", "uz"]
    source_name: str | None
    source_url: str | None
    source_license: str | None
    source_reference: str | None


class DomainNote(BaseModel):
    """A sentence of domain guidance and the reviewed entry it came from."""

    text: str
    source: GuidanceSource


class KnowledgeUse(BaseModel):
    state: Literal["off", "none", "found", "unavailable"]
    available: list[GuidanceSource] = []
    used: list[str] = Field(default=[], description="Labels of the guidance the explanation cited")


class Explanation(BaseModel):
    """Written by the model from the results above; interpretation, not calculation.

    `domain_notes` are the only sourced statements: each names the reviewed entry it came from.
    """

    answer: str
    method: str
    assumptions: list[str]
    follow_ups: list[str]
    domain_notes: list[DomainNote] = []


class Answer(BaseModel):
    status: Literal["answered", "clarification", "unsupported", "no_result", "plan"]
    dataset: AnswerDataset
    plan: AnalysisPlan | None = None
    plan_message_id: UUID | None = None
    steps: list[AnswerStep]
    explanation: Explanation | None
    explanation_state: Literal["written", "withheld", "unavailable", "off", "blocked"]
    knowledge: KnowledgeUse | None = None
    verification_status: Status | None = Field(
        default=None, description="The weakest status of the steps: never better than its parts"
    )
    limitation: str = Field(description="Why nothing was calculated, in the user's language")


class ConversationMessage(BaseModel):
    id: UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    answer: Answer | None = None


class ConversationListItem(BaseModel):
    id: UUID
    workspace_id: UUID
    project_id: UUID
    dataset_id: UUID | None
    dataset_name: str | None
    dataset_is_cleaned: bool | None
    sheet: int
    title: str
    questions: int
    created_at: datetime
    updated_at: datetime


class Conversation(ConversationListItem):
    messages: list[ConversationMessage]


class AskResponse(BaseModel):
    conversation: ConversationListItem
    user: ConversationMessage
    assistant: ConversationMessage
