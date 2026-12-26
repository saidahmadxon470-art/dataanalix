"""The language of a question, told by its words."""

import json
from pathlib import Path

import pytest

from app.analyst import language, prompts

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("question", "way"),
    [
        ("O'tgan oyda qancha sotildi?", "uz"),
        ("otgan oyda qancha sotildi", "uz"),
        ("martda-chi", "uz"),
        ("Рис Девзира qancha sotildi?", "uz"),  # a name in other letters
        ("Revenue ustuni bo'yicha jami qancha?", "uz"),
        ("Ўтган ойда қанча сотилди?", "uzc"),
        ("утган ойда канча сотилди", "uzc"),  # typed on a Russian keyboard
        ("Мартда-чи?", "uzc"),
        ("Сколько продали в прошлом месяце?", "ru"),
        ("Сколько продали guruch?", "ru"),
        ("а в марте", "ru"),
        ("How much did we sell last month?", "en"),
        ("What is the total of Сумма?", "en"),
    ],
)
def test_the_language_of_a_question_is_told_by_its_words(question, way):
    assert language.of(question) == way
    for text in (
        prompts.plan_user({}, [], question),
        prompts.explain_user({"dataset": {}}, question, "[]"),
    ):
        assert f"\nWrite every text in {language.NAMES[way]}." in text


@pytest.mark.parametrize("question", ["top 5", "Samsung?", "", "2026", "show qancha", "Топ 5"])
def test_nothing_is_named_when_the_words_do_not_tell(question):
    assert language.of(question) is None
    assert language.named(question).startswith("the language and the letters of this QUESTION")


def test_a_question_too_short_to_tell_is_answered_in_the_language_of_the_conversation():
    before = [
        {"role": "user", "text": "How much did we sell?"},
        {"role": "assistant", "text": "The total is 12 000."},
        {"role": "user", "text": "Қайси телефон кўп сотилди?"},
        {"role": "assistant", "text": "What the model wrote is not asked for its language."},
    ]
    assert prompts.plan_user({}, before, "Samsung?").count(language.NAMES["uzc"]) == 1
    assert prompts.plan_user({}, before, "Сколько Samsung?").count(language.NAMES["ru"]) == 1
    explained = prompts.explain_user(
        {"dataset": {}}, "Samsung?", "[]", None, "Samsung қанча сотилганини билиш"
    )
    assert explained.endswith(f"Write every text in {language.NAMES['uzc']}.")
    assert "билиш" not in explained


def test_the_questions_of_the_evaluation_are_never_taken_for_another_language():
    cases = [
        case
        for path in (ROOT / "evaluation").rglob("*.json")
        for case in _cases(json.loads(path.read_text(encoding="utf-8")))
    ]
    told = [language.of(question) for question, _ in cases]
    assert len(cases) > 150
    assert all(way in (None, right) for way, (_, right) in zip(told, cases, strict=True))
    assert sum(way is not None for way in told) > 0.8 * len(cases)


def _cases(content) -> list[tuple[str, str]]:
    items = content.get("cases", []) if isinstance(content, dict) else content
    return [(i["question"], i["language"]) for i in items if "question" in i and "language" in i]
