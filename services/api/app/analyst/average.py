"""Questions about what an average day, week or month brings.

"What are my average monthly sales?" was planned as the mean by month. The mean is that of a row,
one sale, so a chart of 2 million stood beside an answer that rightly said 22 million. Others took
the mean of all rows. The arithmetic was right, so no check could see it. For such a question the
mean of the sales has one meaning: their sum by that period, which the engine then averages.
"""

import re

from dataanalix_engine.letters import has, words

from app.analyst import profit

# As `letters` spells them: "ўртача" is "ortacha", "средняя" is "srednyaya".
AVERAGE = re.compile(r"\b([ou]rtacha|sredn|average|avg)")
_SOLD = re.compile(
    r"\b(savdo|sot(?!uvchi)|tush(um|a|d|gan|yap)|aylanma|pul\b|proda(?!v)|v[iy]ruchk|oborot|den[eg]"
    r"|sale|sell(?!er)|sold|revenue|turnover|money)"
)
# The average of one sale, or a price, may be asked for by days and months too.
_OF_ONE = re.compile(
    r"\b(che(k|ck)|receipt|nar[xh]|tsen|price|zakaz|buyurtma|order|sdelk|pokupk|basket|tranza"
    r"|transact|(bir|bitta|1|odn\w+|one|per|each|a) (savdo|sotuv|prodaj|sale|purchase))"
)
# What people earn is not what they sell, and a row of such a table is a month already.
_WAGE = frozenset("maosh oylik oklad zarplat salary wage daromad doxod income stipend".split())

# A word that says it alone ("oyiga", "среднемесячная"), or a name behind one of `_EACH`.
_PERIODS = {
    "day": (r"kunlik|kuniga|kundalik|daily|\w*(dnevn|sutochn)\w+", r"kuni?|kunda|den|sutki|day"),
    "week": (r"haftalik|haftasiga|weekly|\w*nedeln\w+", r"hafta|haftada|nedelyu|week"),
    "month": (r"oylik|oyiga|monthly|\w*mesyachn\w+", r"oy|oyda|mesyats|month"),
    "quarter": (r"choraklik|choragiga|quarterly|\w*kvartaln\w+", r"chorak(da)?|kvartal|quarter"),
    "year": (r"yillik|yiliga|yearly|annual|(sredne|eje)godo?[nv]\w+", r"yil|yilda|god|year"),
}
_EACH = re.compile(r"bir|har|1|v|za|odin|odnu|kajd\w+|per|an?|each|every|average|typical")
# "The last 30 days" and "this month" name a time, not what is averaged.
_A_TIME = re.compile(r"\d+|oxirgi|songgi|o?tgan|shu|bu|last|this|posledn\w+|proshl\w+")


def asked(question: str) -> set[str]:
    """The periods whose average is asked for, if it is one of what was sold or earned."""
    tokens = words(question)
    text = " ".join(tokens)
    if not AVERAGE.search(text) or _OF_ONE.search(text):
        return set()
    if not _SOLD.search(text) and not profit.asked(question):
        return set()
    found = set()
    for at, token in enumerate(tokens):
        before = tokens[at - 1] if at else ""
        earlier = tokens[at - 2] if at > 1 else ""
        for period, (alone, named) in _PERIODS.items():
            if re.fullmatch(alone, token):
                if before == "1" or not _A_TIME.fullmatch(before):
                    found.add(period)
            elif re.fullmatch(named, token) and _EACH.fullmatch(before):
                if not _A_TIME.fullmatch(earlier):
                    found.add(period)
    return found


def of_rows(columns: list[dict]) -> set[int]:
    """The columns that add up to what a period brings."""
    return {
        at
        for at, column in enumerate(columns)
        if column.get("role") in ("sales", "profit", "quantity")
        and not has(words(column["name"]), _WAGE)
    }


def mark(question: str, steps: list[dict]) -> list[dict]:
    """The same steps. In what each of them counts it says of which period the average was asked
    for, if it calculates one: the page and the words of an answer then begin with that."""
    periods = asked(question)
    for step in steps:
        told = step.get("counted")
        if periods and told and not told["compared"]:
            told["average"] = next(
                (g["period"] for g in told["groups"] if g["period"] in periods), None
            )
    return steps


def put_in(spec, asked: set[str], own: set[int], date: int | None) -> None:
    """The sum by the asked period where a step has the mean of a row. Of several branches or goods
    the best come first: when there are many, not all of them are told."""
    measures = [m.model_dump() for m in spec.measures]
    groups = [g.model_dump() for g in spec.group_by]
    if spec.kind == "summary" and spec.columns and own.issuperset(spec.columns):
        measures = [{"fn": "mean", "column": at} for at in spec.columns]
    elif spec.kind == "ranking" and spec.column is not None:
        groups = [{"column": spec.column, "period": None}]
    of_a_row = any(m["fn"] == "mean" and m["column"] in own for m in measures)
    if spec.kind == "trend":
        known = of_a_row and spec.period in asked
    elif spec.kind not in ("aggregate", "summary", "ranking"):
        known = False
    elif any(g["period"] for g in groups):
        known = any(g["period"] in asked for g in groups)
    else:
        [period, *others] = asked
        known = of_a_row and date is not None and not others
        groups.append({"column": date, "period": period})
    if not known:
        return
    summed = [
        m | {"fn": "sum"} if m["fn"] == "mean" and m["column"] in own else m for m in measures
    ]
    mended = spec.model_dump() | {
        "kind": "trend" if spec.kind == "trend" else "aggregate",
        "measures": [m for at, m in enumerate(summed) if m not in summed[:at]],
        "group_by": groups if spec.kind != "trend" else [],
        "columns": [],
        "order": spec.order or ("desc" if len(groups) > 1 else None),
    }
    mended = type(spec).model_validate(mended)
    for name in type(spec).model_fields:
        setattr(spec, name, getattr(mended, name))


def of_a_row(data: dict) -> set[int]:
    """The columns that a result has the mean of, and not the sum. The engine tells what a day
    adds up to with it, which is nonsense for prices: only the question can ask for that."""
    measures = data.get("measures") or [data.get("measure") or {}]
    of = {fn: {m.get("column") for m in measures if m.get("fn") == fn} for fn in ("mean", "sum")}
    return of["mean"] - of["sum"]
