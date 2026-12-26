"""The second exam (experiments/shops): its questions, its judge, and how it is taken. No model or
network is needed: the students here are made up. One answers rightly and has to pass; the others go
wrong in one way each, and the judge has to see it."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "experiments"))

from lab import shop_exam  # noqa: E402
from shops import judge  # noqa: E402

from app.ai.base import AIUnavailable, CompletionResponse  # noqa: E402
from app.analyst import prompts  # noqa: E402

SAY = {
    "uz": {
        "total": "Jami {} so'm bo'ldi.",
        "named": "Eng ko'pi {} ekan: {}.",
        "refuse": "Buni jadvaldan bilib bo'lmaydi. Boshqa nimani hisoblab beray?",
        "12-04": "4-dekabr",
    },
    "uzc": {
        "total": "Жами {} сўм бўлди.",
        "named": "Энг кўпи {} экан: {}.",
        "refuse": "Буни жадвалдан билиб бўлмайди. Бошқа нимани ҳисоблаб берай?",
        "12-04": "4 декабрь",
    },
    "ru": {
        "total": "Всего получилось {} сум.",
        "named": "Больше всего у «{}»: {}.",
        "refuse": "Это нельзя узнать из таблицы. Что ещё посчитать?",
        "12-04": "4 декабря",
    },
}  # fmt: skip


def spaced(number: float) -> str:
    whole, _, rest = f"{number:,.2f}".partition(".")
    return whole.replace(",", " ") + ("" if rest == "00" else f",{rest}")


class Student:
    """Plans what is written beside each question, and says the right number in its language."""

    name = model = "student"

    def __init__(self, exam: shop_exam.Exam):
        titles = {setup.dataset["name"]: shop for shop, setup in exam.setups.items()}
        self.exam = exam
        self.questions = {(q["shop"], q["question"]): q for q in exam.questions}
        self.shop = lambda about: titles[about.get("dataset", about)["name"]]

    async def complete(self, request) -> CompletionResponse:
        said = dict(
            re.findall(
                r"^(dataset = |results = |QUESTION: )(.*)$", request.messages[1].content, re.M
            )
        )
        shop = self.shop(json.loads(said["dataset = "]))
        question = self.questions[shop, json.loads(said["QUESTION: "])]
        if request.schema_name == "analysis_plan":
            answer = self.plan(question)
        else:
            answer = {"answer": self.words(question, said["results = "]), "method": "",
                      "assumptions": [], "follow_ups": [], "domain_notes": []}  # fmt: skip
        return CompletionResponse(text=json.dumps(answer), provider="student", model="student")

    def steps(self, question: dict) -> list[dict] | None:
        return question["plan"]

    def plan(self, question: dict) -> dict:
        steps = self.steps(question)
        return {
            "status": "ready" if steps else "unsupported",
            "message": "" if steps else SAY[question["way"]]["refuse"],
            "objective": "",
            "assumptions": [],
            "steps": [self.step(question, step) for step in steps or []],
            "names": self.names(question),
        }

    def names(self, question: dict) -> list[dict]:
        """What each name is called in the two other languages: the same question has it there."""

        def named(step: dict) -> list:
            filters = [value for _, _, *values in step.get("filters", []) for value in values]
            return [step.get("first"), step.get("second"), *filters]

        number = question["id"].rsplit("-", 1)[0]
        ways = [q["plan"] or [] for q in self.exam.questions if q["id"].startswith(f"{number}-")]
        said = [[name for step in plan for name in named(step)] for plan in ways]
        return [
            {"written": name, "also": [other for other in names if other != name]}
            for names in zip(*said, strict=True)
            for name in dict.fromkeys(names)
            if isinstance(name, str)
        ]

    def step(self, question: dict, wanted: dict) -> dict:
        at = self.exam.setups[question["shop"]].names.index
        step = {
            "title": "", "why": "", "columns": [], "column": None, "group_by": [], "measures": [],
            "period": None, "order": None, "limit": None, "first": None, "second": None,
        } | wanted  # fmt: skip
        return step | {
            "column": None if step["column"] is None else at(step["column"]),
            "measures": [
                {"fn": fn, "column": None if column is None else at(column)}
                for fn, column in step["measures"]
            ],
            "group_by": [{"column": at(c), "period": period} for c, period in step["group_by"]],
            "filters": [
                {"column": at(column), "op": op, "values": [str(v) for v in values]}
                for column, op, *values in step.get("filters", [])
            ],
        }

    def words(self, question: dict, results: str) -> str:
        """Says the right answer that is among the results."""
        say = SAY[question["way"]]
        there = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", results)]
        for right in question["right"]:
            named = [pair for pair in right.get("named", []) if self.has(there, pair[1])]
            numbers = [n for n in right.get("values", []) if self.has(there, n)]
            if named:
                return " ".join(
                    say["named"].format(say.get(name[5:], name), spaced(number))
                    for name, number in named[: right["say"]]
                )
            if numbers and len(numbers) >= right["say"]:
                return say["total"].format(", ".join(map(spaced, numbers[:4])))
        return say["refuse"]

    @staticmethod
    def has(there: list[float], number: float) -> bool:
        return any(judge.same(number, x) for x in there)


@pytest.fixture(scope="module")
def exams(tmp_path_factory):
    return {
        part: shop_exam.Exam(part, tmp_path_factory.mktemp(part)) for part in ("exam", "practice")
    }


@pytest.fixture(scope="module")
def exam(exams):
    return exams["exam"]


def sit(exam, student=Student, *, way: str | None = None, ids=None) -> dict[str, dict]:
    ids = ids or [q["id"] for q in exam.questions if way in (None, q["way"])]
    results, _ = shop_exam.sit(exam, lambda: student(exam), ids=ids)
    return {r["id"]: r for r in results}


def test_the_files_are_what_the_program_writes():
    make = [sys.executable, str(ROOT / "experiments" / "shops" / "make.py"), "--check"]
    done = subprocess.run(make, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stdout + done.stderr


def test_every_question_is_asked_in_three_ways_of_writing(exams):
    for exam in exams.values():
        seen = {}
        for q in exam.questions:
            seen.setdefault(q["id"].rsplit("-", 1)[0], []).append(q["way"])
            assert judge.written_in(q["question"], exam.names[q["shop"]]) in (None, q["way"], "en")
        assert set(map(tuple, seen.values())) == {("uz", "uzc", "ru")}
        assert len({(q["shop"], q["question"]) for q in exam.questions}) == len(exam.questions)


@pytest.mark.parametrize("part", ["exam", "practice"])
def test_a_student_who_answers_rightly_passes(exams, part):
    results = sit(exams[part])
    assert [f"{r['id']}: {r}" for r in results.values() if not r["passed"]] == []


# --- students who go wrong -----------------------------------------------------------------------


class ForgetsConditions(Student):
    """The whole table in place of one month or one thing."""

    def steps(self, question):
        return [step | {"filters": []} for step in question["plan"] or []]


class CountsRows(Student):
    """How many sales there were, whatever is asked."""

    def steps(self, question):
        return [step | {"measures": [["count", None]]} for step in question["plan"] or []]


class NeverRefuses(Student):
    def steps(self, question):
        everything = {"kind": "aggregate", "measures": [["count", None]]}
        return question["plan"] or [everything]

    def words(self, question, results):
        said = super().words(question, results)
        return said if question["plan"] else SAY[question["way"]]["total"].format("")


class AlwaysRefuses(Student):
    def steps(self, question):
        return None


class SaysNoNumber(Student):
    def words(self, question, results):
        return {"uz": "Javob jadvalda ko'rsatilgan.", "uzc": "Жавоб жадвалда кўрсатилган.",
                "ru": "Ответ показан в таблице."}[question["way"]]  # fmt: skip


class SaysAnotherNumber(Student):
    """A number that is not in the results. The product holds such a text back."""

    def words(self, question, results):
        return super().words(question, results) + " (+98 765 432)"


class WritesInOtherLetters(Student):
    def words(self, question, results):
        other = {"uz": "uzc", "uzc": "ru", "ru": "uz"}[question["way"]]
        return super().words(question | {"way": other}, results)


class NamesAnotherFirst(Student):
    def words(self, question, results):
        named = [name for right in question["right"] for name, _ in right.get("named", [])]
        there = dict(re.findall(r'"(?:value|key)": \[?"([^"]+)"\]?(, )', results))
        other = next((name for name in there if name not in named), "")
        return f"{other}. {super().words(question, results)}"


def refusable(question: dict) -> bool:
    return any(right.get("refuse") for right in question["right"])


def filtered(question: dict) -> bool:
    return any(step.get("filters") for step in question["plan"] or [])


def ids(exam, chosen=lambda question: True, way: str = "uz") -> set[str]:
    return {q["id"] for q in exam.questions if q["way"] == way and chosen(q)}


def passed(exam, student) -> set[str]:
    return {i for i, r in sit(exam, student, way="uz").items() if r["passed"]}


def only_refused(question: dict) -> bool:
    return not question["plan"]


def test_wrong_numbers_do_not_pass(exam):
    # The most profitable telephone is also the most profitable thing in that shop.
    assert passed(exam, ForgetsConditions) & ids(exam, filtered) == {"telefon-02-uz"}
    # "What sells best", "the worst three", "which branch", "which customer" and "how is it going"
    # may also be answered by the number of sales.
    counted = {"oziq-03-uz", "oziq-08-uz", "qurilish-01-uz", "qurilish-06-uz", "qurilish-08-uz",
               "telefon-12-uz"}  # fmt: skip
    assert passed(exam, CountsRows) == counted | ids(exam, only_refused)


def test_what_a_table_does_not_know_has_to_be_refused_and_nothing_else(exam):
    assert ids(exam) - passed(exam, NeverRefuses) == ids(exam, only_refused)
    assert passed(exam, AlwaysRefuses) == ids(exam, refusable)


def test_the_answer_has_to_be_said_in_words(exam):
    assert passed(exam, SaysNoNumber) == ids(exam, only_refused)
    first = {q["id"] for q in exam.questions if any(right.get("first") for right in q["right"])}
    assert ids(exam) - passed(exam, NamesAnotherFirst) == ids(exam) & first
    held_back = sit(exam, SaysAnotherNumber, way="uz")
    assert {i for i, r in held_back.items() if r["passed"]} == ids(exam, only_refused)
    assert {r["state"] for r in held_back.values()} == {None, "withheld"}


@pytest.mark.parametrize("way", judge.WAYS)
def test_the_answer_has_to_be_in_the_letters_of_the_question(exam, way):
    results = sit(exam, WritesInOtherLetters, way=way)
    assert {i for i, r in results.items() if r["passed"]} == ids(exam, only_refused, way)
    assert all(r["numbers"] and r["words"] for r in results.values())


@pytest.mark.parametrize("part", ["exam", "practice"])
def test_the_instructions_give_nothing_of_the_questions_away(exams, part):
    """An example in the instructions that is asked about too would be an answer told in advance."""
    exam = exams[part]
    asked = [value for q in exam.questions for step in q["plan"] or []
             for _, _, *values in step.get("filters", []) for value in values]  # fmt: skip
    cells = [name for setup in exam.setups.values() for name in shop_exam.names_in(setup)
             if name not in setup.names]  # fmt: skip
    words = {word.casefold() for text in [*asked, *cells]
             for word in re.findall(r"[^\W\d_]{3,}", str(text))}  # fmt: skip
    assert len(words) > 30
    assert words & set(re.findall(r"\w+", prompts.PLAN_SYSTEM.casefold())) == set()


def test_a_question_that_the_host_did_not_answer_is_not_counted(exam):
    class Busy(Student):
        async def complete(self, request):
            raise AIUnavailable("busy")

    results = list(sit(exam, Busy, ids=["oziq-01-uz"]).values())
    assert results[0]["status"] == "no answer"
    assert shop_exam.totals(results)["all"]["of"] == 0


def test_a_run_is_read_and_judged_again(exams, capsys):
    results = list(sit(exams["practice"], AlwaysRefuses, way="ru").values())
    done = {"meta": {"exam": "practice"}, "results": results, "totals": shop_exam.totals(results)}
    assert json.loads(shop_exam.written(done)) == json.loads(json.dumps(done))
    for r in results:
        r |= {"passed": True, "numbers": True}
    assert shop_exam.again(done, exams["practice"])["totals"]["ru"]["passed"] == 2
    shop_exam.read(done, missed=True)
    assert "kiyim-01-ru" in capsys.readouterr().out


# --- the parts of the judge ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("8 042 500 so'm", 8_042_500),
        ("8,042,500", 8_042_500),
        ("8.042.500", 8_042_500),
        ("8\u00a0042\u00a0500", 8_042_500),
        ("8042500so'm", 8_042_500),
        ("8,04 mln so'm", 8_042_500),
        ("8 million 42 ming 500 so'm", 8_042_000),
        ("8 млн 42 тыс.", 8_042_000),
        ("8 миллион 42 минг сўм", 8_042_000),
        ("749ta", 749),
        ("749 ta qop", 749),
        ("12.345", 12_345),
        ("12,3", 12.3),
        ("549 293,45", 549_293.448),
        ("(-1 382 500)", 1_382_500),
    ],
)
def test_numbers_are_read_as_people_write_them(text, number):
    assert judge.said(number, text)


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("8 542 500 so'm", 8_042_500),
        ("8 mln so'm", 8_142_500),
        ("804 250", 8_042_500),
        ("2026", 26),
        ("7490 ta", 749),
        ("1.5L", 1_500),
        ("iPhone 13", 1_300),
    ],
)
def test_another_number_is_not_the_right_one(text, number):
    assert not judge.said(number, text)


def test_a_person_sees_the_total_the_groups_and_the_average_of_the_days():
    groups = [{"key": ["2026-10-01"], "values": [10.0]}, {"key": ["2026-10-02"], "values": [50.0]}]
    data = {"groups": groups, "totals": [30.0]}
    step = {"status": "succeeded", "verification": {"status": "verified"}, "data": data}
    seen = [("", 30.0), ("2026-10-01", 10.0), ("2026-10-02", 50.0)]
    assert judge.shown([step | {"operation": "aggregate"}]) == seen  # an older engine
    data["averages"] = [{"key": ["Chorsu"], "average": 45.0}, {"average": 60.0}]
    assert judge.shown([step | {"operation": "aggregate"}]) == [*seen, ("Chorsu", 45), ("", 60)]
    trend = {"series": [{"period": "2026-10", "result": 60.0}], "averages": [{"average": 60.0}]}
    assert judge.shown([step | {"operation": "trend", "data": trend}]) == [("2026-10", 60)] + [
        ("", 60)
    ]


def test_names_are_found_in_any_letters_and_in_part():
    rice, other = "Рис Лазер 1кг", "Рис Девзира 1кг"
    assert judge.place("Eng yaxshi Рис Лазер sotilgan", rice, [other]) == 11
    assert judge.place("Eng yaxshi ris lazer sotilgan", rice, [other]) == 11
    assert judge.place("Eng yaxshi Рис sotilgan", rice, [other]) is None  # which of the two?
    assert judge.place("Eng yaxshi filial Chilonzor", "Чиланзар", ["Сергели", "Юнусабад"]) == 18
    assert judge.place("Yunusobodda kam", "Юнусабад", ["Чиланзар"]) == 0
    assert judge.place("Samsung A55 yaxshi", "Samsung A54 256GB", ["Samsung A15 128GB"]) is None
    assert judge.place("Mahsulotlar ichida M ko'p", "M", ["L", "XL"]) == 19  # not "Mahsulot"
    for text in (
        "4-dekabr",
        "4 декабря",
        "04.12.2026",
        "2026-12-04",
        "December 4",
        "2026-yil 4-dek",
    ):
        assert judge.place(text, "2026-12-04", []) is not None
    for text in ("14-dekabr", "4-noyabr", "04.11.2026", "2026-12-14"):
        assert judge.place(text, "2026-12-04", []) is None


@pytest.mark.parametrize(
    ("text", "way"),
    [
        ("Noyabrda jami 8 042 500 so'm savdo bo'lgan.", "uz"),
        ("Ноябрда жами 8 042 500 сўм савдо бўлган.", "uzc"),
        ("В ноябре продали на 8 042 500 сум, это больше, чем в октябре.", "ru"),
        ("The total for November is 8,042,500.", "en"),
        ("Энг кўп сотилган маҳсулот — Рис Лазер 1кг.", "uzc"),
        ("Eng ko'p sotilgan mahsulot — Рис Лазер 1кг.", "uz"),
        ("Больше всего продали Non.", "ru"),
        ("8 042 500", None),
    ],
)
def test_the_way_of_writing_is_told_without_the_names_of_the_table(text, way):
    assert judge.written_in(text, ["Рис Лазер 1кг", "Non"]) == way


def test_the_person_picks_only_what_they_mean(exam):
    setup = exam.setups["oziq"]
    at = setup.names.index("mahsulot")
    question = next(q for q in exam.questions if q["id"] == "oziq-05-uz")

    def choice(*keys):
        options = [{"key": key, "label": key, "every": every} for key, every in keys]
        return {
            "at": at,
            "key": "choy",
            "column": "mahsulot",
            "written": "choy",
            "options": options,
        }

    both = question["means"][0]["values"]
    names = [key for key, values in setup.look(at).names.items() if set(values) & set(both)]
    assert len(names) == 2
    assert (
        judge.pick(question, choice((names[0], False), (names[1], False)), setup.look, {}) is None
    )
    assert judge.pick(question, choice(("non", False), ("cho", True)), setup.look, {}) is None
