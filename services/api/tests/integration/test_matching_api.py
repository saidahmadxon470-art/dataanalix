# ruff: noqa: F811
"""Names in a question that the table writes otherwise, or does not have, against the real
database with a scripted model: what is read as what, the question back, and the answer to it."""

import json

import pytest
from test_analyst_api import (  # noqa: F401  (fixtures and helpers)
    Model,
    explained,
    ready,
    runs,
    start,
    step,
    use,
)
from test_planner_api import ask, reopened
from test_preview_api import api, cache_dir, upload  # noqa: F401

pytestmark = pytest.mark.integration

CHANNEL, PRODUCT, SALES = range(3)
SHOP = (
    "channel,product,sales\n"
    "online,Телефон Samsung A54,100\n"
    "online,Телефон Redmi 12,200\n"
    "store,Чойнак,300\n"
    "store,Telefon g'ilofi,400\n"
).encode()


def total(column, op, *values):
    return step(
        "aggregate", title="Sales", measures=[{"fn": "sum", "column": SALES}],
        filters=[{"column": column, "op": op, "values": list(values)}],
    )  # fmt: skip


def pick(api, user, body, *picks, message=None):
    cid, asked = body["conversation"]["id"], message or body["assistant"]["id"]
    return api.post(
        f"/api/v1/conversations/{cid}/plans/{asked}/run",
        json={"picks": list(picks)}, headers=user.headers,
    )  # fmt: skip


def result(answer):
    return answer["steps"][0]["result"]["data"]["totals"][0]


def analyses(admin, user_id):
    """The analyses that were counted against the limit."""
    return admin.run(
        "select count(*) from public.usage_events"
        " where user_id = :u and event_type = 'analysis_run' and state = 'settled'",
        u=user_id,
    )[0][0]


def test_a_name_in_other_letters_is_found_and_the_answer_says_so(api, admin, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, SHOP)
    model = use(Model(plan=ready(total(CHANNEL, "eq", "Online")), explain=explained("300 in all.")))
    made = start(api, tree, dataset["id"], "Online sales?").json()
    answer = made["assistant"]["answer"]
    assert answer["status"] == "answered" and result(answer) == 300
    assert answer["steps"][0]["verification"]["status"] == "verified"
    read = {
        "column": "channel", "written": "Online", "found": ["online"], "count": 1,
        "every": False, "picked": False, "left_out": [],
    }  # fmt: skip
    assert answer["steps"][0]["names"] == [read] == answer["plan"]["steps"][0]["names"]
    assert answer["plan"]["choices"] == []
    # What the model explains is the calculation itself, as always.
    sent = model.calls("explanation")[0].messages[1].content
    assert '"value": "online"' in sent and "left_out" not in sent
    # An older answer has the names in its own step, and is still told.
    admin.run(
        "update public.messages set metadata = jsonb_set(metadata #- '{plan,steps,0,names}',"
        " '{steps,0,names}', metadata #> '{plan,steps,0,names}') where id = :id",
        id=made["assistant"]["id"],
    )
    older = reopened(api, tree.user, made["conversation"]["id"])["messages"][-1]["answer"]
    assert older["steps"][0]["names"] == [read] and older["plan"]["steps"][0]["names"] == []


def test_every_name_with_a_word_in_it_is_counted_in_both_alphabets(api, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, SHOP)
    use(Model(plan=ready(total(PRODUCT, "contains", "telefon")), explain=explained("700.")))
    answer = start(api, tree, dataset["id"], "Telefonlar?").json()["assistant"]["answer"]
    assert result(answer) == 700 and answer["steps"][0]["verification"]["status"] == "verified"
    (read,) = answer["steps"][0]["names"]
    assert (read["found"], read["count"], read["every"]) == (["Телефон", "Telefon"], 3, True)


GOODS = (
    "channel,product,sales\n"
    "store,Чай Ахмад 200г,100\n"
    "store,Choy Toshkent,200\n"
    "store,Чойнак,400\n"
    "store,Шакар,800\n"
).encode()
TEA = {"names": [{"written": "choy", "also": ["чай", "tea"]}]}


def test_goods_in_another_language_are_counted_and_the_answer_says_so(api, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, GOODS)
    use(Model(plan=ready(total(PRODUCT, "contains", "choy")) | TEA, explain=explained("300.")))
    answer = start(api, tree, dataset["id"], "Choydan qancha?").json()["assistant"]["answer"]
    # A teapot is not tea, although its name begins with the word.
    assert result(answer) == 300 and answer["steps"][0]["verification"]["status"] == "verified"
    (read,) = answer["steps"][0]["names"]
    assert (read["found"], read["count"], read["every"]) == (["Чай", "Choy"], 2, True)


def test_a_pick_leaves_the_other_names_of_the_step_as_they_were_read(api, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, GOODS)
    step = total(PRODUCT, "contains", "choy", "qand")
    use(Model(plan=ready(step) | TEA, explain=explained("1100.")))
    asked = start(api, tree, dataset["id"], "Choy va qanddan qancha?").json()
    (choice,) = asked["assistant"]["answer"]["plan"]["choices"]
    assert choice["written"] == "qand"
    sugar = [option["label"] for option in choice["options"]].index("Шакар")
    answer = pick(api, tree.user, asked, sugar).json()["assistant"]["answer"]
    assert result(answer) == 1100 and answer["steps"][0]["verification"]["status"] == "verified"
    assert {n["written"]: n["found"] for n in answer["steps"][0]["names"]} == {
        "choy": ["Чай", "Choy"], "qand": ["Шакар"],
    }  # fmt: skip


def test_a_month_in_a_question_has_all_the_sales_of_its_last_day(api, make_tree, use):
    tree = make_tree()
    rows = "2026-10-01 09:00:00,1\n2026-10-31 18:40:00,10\n2026-11-01 08:00:00,100\n"
    dataset = upload(api, tree, f"sold,sales\n{rows}".encode())
    october = step(
        "aggregate", title="October", measures=[{"fn": "sum", "column": 1}],
        filters=[{"column": 0, "op": "between", "values": ["2026-10-01", "2026-10-31"]}],
    )  # fmt: skip
    use(Model(plan=ready(october), explain=explained("11.")))
    answer = start(api, tree, dataset["id"], "Oktabrda qancha?").json()["assistant"]["answer"]
    assert result(answer) == 11 and answer["steps"][0]["verification"]["status"] == "verified"


def test_a_name_that_is_not_there_is_asked_about_and_the_pick_is_calculated(
    api, admin, make_tree, use
):
    tree, other = make_tree(), make_tree()
    dataset = upload(api, tree, SHOP)
    plan = ready(total(CHANNEL, "eq", "Onlayn")) | {"objective": "Online sales"}
    model = use(Model(plan=plan, explain=explained("300 in all.")))
    asked = start(api, tree, dataset["id"], "Onlayn sotuv qancha?").json()
    answer = asked["assistant"]["answer"]
    assert answer["status"] == "plan" and answer["steps"] == []
    assert answer["plan"]["state"] == "awaiting" and answer["plan"]["needs_confirmation"]
    assert answer["plan"]["confirmation_reason"] == "name_missing"
    assert answer["plan"]["steps"][0]["counted"] is None  # not known before the pick
    assert answer["plan"]["choices"] == [{
        "column": "channel", "written": "Onlayn", "more": 0,
        "options": [{"label": "online", "count": 1, "every": False},
                    {"label": "store", "count": 1, "every": False}],
    }]  # fmt: skip
    # Nothing was calculated, explained or counted.
    assert runs(api, tree.user, dataset["id"]) == [] and model.calls("explanation") == []
    assert analyses(admin, tree.user.id) == 0

    for wrong in ([], [0, 0], [2]):
        refused = pick(api, tree.user, asked, *wrong)
        assert refused.status_code == 422, wrong
        assert refused.json()["error"]["code"] == "analyst_pick_needed"
    assert pick(api, tree.user, asked, -1).status_code == 422
    assert pick(api, other.user, asked, 0).status_code == 404
    assert runs(api, tree.user, dataset["id"]) == [] and analyses(admin, tree.user.id) == 0

    done = pick(api, tree.user, asked, 0)
    assert done.status_code == 200, done.text
    answer = done.json()["assistant"]["answer"]
    assert answer["status"] == "answered" and result(answer) == 300
    assert answer["steps"][0]["verification"]["status"] == "verified"
    (read,) = answer["steps"][0]["names"]
    assert (read["written"], read["found"], read["picked"]) == ("Onlayn", ["online"], True)
    (condition,) = answer["steps"][0]["counted"]["conditions"]
    assert (condition["column"], condition["values"]) == ("channel", ["online"])
    assert answer["plan"]["choices"] == [] and len(model.calls("analysis_plan")) == 1
    assert len(runs(api, tree.user, dataset["id"])) == 1 and analyses(admin, tree.user.id) == 1

    again = pick(api, tree.user, asked, 1)
    assert again.status_code == 409 and again.json()["error"]["code"] == "analyst_plan_already_run"
    messages = reopened(api, tree.user, asked["conversation"]["id"])["messages"]
    assert messages[1]["answer"]["plan"]["state"] == "run"
    assert messages[1]["answer"]["plan"]["choices"][0]["written"] == "Onlayn"


def test_the_model_is_never_shown_the_names_that_the_person_is(api, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, SHOP)
    model = use(Model(plan=ready(total(CHANNEL, "eq", "Onlayn")), explain=explained("Ok.")))
    asked = start(api, tree, dataset["id"], "Onlayn sotuv?").json()
    assert "Onlayn" in asked["assistant"]["content"]
    assert ask(api, tree.user, asked["conversation"]["id"], "Yana?").status_code == 200
    sent = [r.messages[1].content for r in model.calls("analysis_plan")]
    assert len(sent) == 2 and 'has no \\"Onlayn\\"' in sent[1]  # what was asked, in the history
    assert not any(name in text for text in sent for name in ('"store"', "Redmi", "Чойнак"))


def test_a_pick_that_the_table_does_not_have_is_refused(api, admin, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, SHOP)
    use(Model(plan=ready(total(CHANNEL, "eq", "Onlayn")), explain=explained("Ok.")))
    asked = start(api, tree, dataset["id"], "Onlayn sotuv?").json()
    admin.run(
        "update public.messages set metadata = jsonb_set(metadata,"
        " '{plan,choices,0,options,0,key}', '\"other\"') where id = :id",
        id=asked["assistant"]["id"],
    )
    refused = pick(api, tree.user, asked, 0)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "analyst_plan_stale"
    assert runs(api, tree.user, dataset["id"]) == []


def test_the_longest_question_back_can_be_stored(api, admin, make_tree, use):
    """A message may take 64 KB, and names can be long. In Cyrillic a letter takes two bytes."""
    tree = make_tree()
    long = "Маҳсулотнинг жуда узун номи " * 4
    rows = "".join(f"online,{long}{n:04d},1\n" for n in range(300))
    dataset = upload(api, tree, f"channel,product,sales\n{rows}".encode())
    unknown = [f"Noma'lum {letter}" for letter in "abcdefgh"]
    steps = [total(PRODUCT, "in", *unknown) for _ in range(5)]
    use(Model(plan=ready(*steps), explain=explained("Ok.")))
    asked = start(api, tree, dataset["id"], "Hammasi?")
    assert asked.status_code == 201, asked.text
    choices = asked.json()["assistant"]["answer"]["plan"]["choices"]
    assert [c["written"] for c in choices] == unknown
    done = pick(api, tree.user, asked.json(), *range(8))
    assert done.status_code == 200, done.text
    assert result(done.json()["assistant"]["answer"]) == 8
    assert len(json.dumps(done.json()["assistant"])) < 200_000
    sizes = admin.run(
        "select pg_column_size(metadata) from public.messages where conversation_id = :id",
        id=asked.json()["conversation"]["id"],
    )
    assert max(size for (size,) in sizes) < 50_000  # some room is left
