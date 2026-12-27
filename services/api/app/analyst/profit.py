"""Questions about profit and loss, for a table that has a column of profit.

"Which products were sold at a loss?" was planned as the sales of all products, and answered with a
list of everything that was sold. The arithmetic was right, so no check could see it. A plan that
adds up sales for such a question, and nowhere reads the profit, has one meaning.
"""

from dataanalix_engine.letters import words

# As `letters` spells them: "прибыль" is "pribil", "убыток" is "ubitok", "зиён" is "ziyon".
_GAIN = ("foyda", "pribil", "pribyl", "profit", "marja", "margin", "rentabel")
_LOSS = ("zarar", "ziyon", "ubit", "ubyt", "loss", "minusga", "minusda")
_OTHERS = ("foydalan", "lossless")  # "to use": "foydalanuvchi" is a user
_LOSING = {"lose", "loses", "losing", "lost"}

# Told to the model beside the column, because its name alone was not always understood.
ABOUT = (
    "The profit of each row, worked out already: below zero is a loss. A question about profit, "
    "gain, loss or what pays off is about this column, never about the money of sales. What brings "
    "a loss is found by the sum of it for each good, place or day, the smallest first, without a "
    "filter on it."
)


def _starts(tokens: list[str], stems: tuple[str, ...]) -> bool:
    return any(token.startswith(stems) and not token.startswith(_OTHERS) for token in tokens)


def _gain(question: str) -> bool:
    return _starts(words(question), _GAIN)


def _loss(question: str) -> bool:
    tokens = words(question)
    pairs = set(zip(tokens, tokens[1:], strict=False))
    return (
        _starts(tokens, _LOSS)
        or ("v", "minus") in pairs
        or ("money" in tokens and not _LOSING.isdisjoint(tokens))
    )


def asked(question: str) -> bool:
    return _gain(question) or _loss(question)


def only_loss(question: str) -> bool:
    return _loss(question) and not _gain(question)


def forgotten(question: str, steps: list[dict], columns: list[dict]) -> dict[str, int] | None:
    """Where the sales and the profit are, if the question is about profit and no step reads it."""
    at = {column["role"]: i for i, column in enumerate(columns) if "role" in column}
    if not {"sales", "profit"} <= at.keys() or not asked(question):
        return None
    read = {name for step in steps for name in step["columns"]}
    return None if columns[at["profit"]]["name"] in read else at


def put_in(spec, at: dict[str, int], losing: bool) -> None:
    """The profit where the step has the sales; beside them where there is room for both."""
    sold = [m for m in spec.measures if m.column == at["sales"] and m.fn != "count"]
    if sold:
        made = [m.model_copy(update={"column": at["profit"]}) for m in sold]
        spec.measures = [*made, *spec.measures][:8] if spec.kind == "aggregate" else made
        if losing and spec.order:
            spec.order = "asc"
    elif spec.kind == "summary" and at["sales"] in spec.columns:
        spec.columns = [at["profit"], *spec.columns]
