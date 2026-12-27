from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.common import Input, Language
from app.schemas.verification import Status, Verification

Question = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class StartConversation(Input):
    dataset_id: UUID = Field(description="An original or a cleaned version: each is a dataset")
    sheet: int | None = Field(
        default=None, ge=0, le=49, description="Without one, the sheet that the desk is made from"
    )
    question: Question
    review: bool = Field(
        default=False, description="Show the plan first and calculate only after confirmation"
    )


class AskQuestion(Input):
    question: Question
    review: bool = Field(
        default=False, description="Show the plan first and calculate only after confirmation"
    )


class RunPlan(Input):
    picks: list[Annotated[int, Field(ge=0, le=99)]] = Field(
        default=[],
        max_length=20,
        description="For a plan with `choices`: the position of the picked option, one for each",
    )


class AnswerDataset(BaseModel):
    id: UUID
    name: str
    version: Literal["original", "cleaned"]
    sheet: int
    sheet_name: str | None = None  # not known of older answers


class NameRead(BaseModel):
    """A name in the question that the table writes otherwise, or that stands for several there."""

    column: str
    written: str
    found: list[str] = Field(description="The first of the table's names it was read as")
    count: int = Field(description="How many names it was read as")
    every: bool = Field(
        default=False, description="All the names with one of `found` in them, not only these"
    )
    picked: bool = Field(default=False, description="The user picked it when asked")
    left_out: list[str] = Field(
        default=[],
        description="Not counted: other ways of writing it, which a comparison could not take in,"
        " and names that have another form of the word",
    )


class CountedMeasure(BaseModel):
    """`per` is the sum of the first column by how many different values the second one has."""

    fn: Literal[
        "count", "unique", "sum", "mean", "median", "min", "max", "variance", "std_dev",
        "summary", "distribution", "correlation", "duplicates", "per",
    ]  # fmt: skip
    columns: list[str] = Field(description="None for a number of rows")


class CountedGroup(BaseModel):
    column: str
    period: Literal["day", "week", "month", "quarter", "year"] | None = None


class CountedCondition(BaseModel):
    """A condition on the rows. A day is told as `YYYY-MM-DD` and is in: "before 1 November" is
    `lte` 31 October. A value with a time in it is a moment, `YYYY-MM-DDTHH:MM:SS`."""

    column: str
    kind: Literal["text", "number", "date"] = Field(description="What `values` are")
    op: Literal[
        "in", "ne", "contains", "gt", "gte", "lt", "lte", "between", "is_missing", "not_missing"
    ] = Field(description="`ne`: none of the values; `contains`: any of them")
    values: list[str] = Field(description="The first ones; both ends of a range")
    count: int = Field(description="How many values the condition has")


class Counted(BaseModel):
    """What a step counts, read from its request to the engine and never from the model's words."""

    measures: list[CountedMeasure]
    groups: list[CountedGroup]
    compared: list[str] = Field(description="The two sides of a comparison, else empty")
    conditions: list[CountedCondition] = Field(description="All must hold")
    whole: list[str] = Field(
        description="Columns that people ask by (goods, time, place, payment, people...) and that"
        " no measure, group or condition has: all of each was counted"
    )
    average: Literal["day", "week", "month", "quarter", "year", "receipt"] | None = Field(
        default=None,
        description="The question asked what this period comes to on average: the `averages` of"
        " the result are the answer, and its groups what they were made of. Of the average"
        " `receipt` the ratio is the answer",
    )


class NameOption(BaseModel):
    label: str
    count: int = Field(description="How many names of the column it stands for")
    every: bool = Field(default=False, description="All the names with `label` in them")


class NameChoice(BaseModel):
    """A name that the column does not have, and the names that the user can pick instead, the
    likeliest first."""

    column: str
    written: str
    options: list[NameOption]
    more: int = Field(description="How many names of the column are not among the options")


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
    names: list[NameRead] = []
    counted: Counted | None = Field(
        default=None, description="None for a step that cannot run, or waits for a name"
    )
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
    choices: list[NameChoice] = Field(
        default=[], description="What the user has to pick before the plan can run"
    )
    validation: list[PlanCheck]
    assumptions: list[str]
    limitations: list[str]
    needs_confirmation: bool
    confirmation_reason: Literal["requested", "many_steps", "partial", "name_missing"] | None = None
    state: Literal["awaiting", "run", "skipped"] | None = Field(
        default=None, description="Only for a plan that waited for confirmation"
    )


class LeftOut(BaseModel):
    column: str
    count: int = Field(description="Rows that were taken and have no number in this column")


class AnswerStep(BaseModel):
    kind: str
    title: str
    operation: str | None = None
    status: Literal["succeeded", "failed"]
    why: str = ""
    empty: bool = Field(default=False, description="No row matched: no data, not a result of 0")
    error_code: str | None = None
    columns: list[str] = []
    names: list[NameRead] = []
    counted: Counted | None = Field(
        default=None, description="None for a step that never ran, and for older answers"
    )
    left_out: list[LeftOut] = Field(
        default=[], description="What the number does not hold: a price that was not written"
    )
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
    language: Language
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
