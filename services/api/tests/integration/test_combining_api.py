"""Files made into one, and notes about days, against the real local database and Storage."""

import csv
import io
import time

import pytest
from test_preview_api import api, cache_dir, upload  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration

OCTOBER = (
    b"Sana;Mahsulot;Soni;Summa\n01.10.2026;Non;2;8000\n02.10.2026;Choy;1;15000\n"
    b"03.10.2026;Suv;3;9000\n"
)
NOVEMBER = b"Sana;Mahsulot;Soni;Summa\n01.11.2026;Non;1;4000\n02.11.2026;Suv;2;6000\n"
COSTS = b"Mahsulot;Tannarx\nNon;3000\nChoy;11000\nSuv;2000\n"


def ask(api, user, path, body, method="post"):  # noqa: F811
    for _ in range(200):
        response = getattr(api, method)(f"/api/v1{path}", json=body, headers=user.headers)
        if response.status_code == 200 and response.json().get("status") == "preparing":
            time.sleep(0.05)
            continue
        return response
    raise AssertionError("still preparing")


def files(api, tree, *contents):  # noqa: F811
    return [
        upload(api, tree, content, name=f"file-{n}.csv")["id"] for n, content in enumerate(contents)
    ]


def test_months_and_then_a_price_list_give_the_profit(api, make_tree):  # noqa: F811
    tree = make_tree()
    october, november, costs = files(api, tree, OCTOBER, NOVEMBER, COSTS)

    wanted = {"datasets": [october, november], "source_column": "Fayl"}
    seen = ask(api, tree.user, "/combinations/preview", wanted).json()
    assert (seen["status"], seen["summary"]["mode"], seen["summary"]["rows"]) == (
        "ready",
        "stack",
        5,
    )
    saved = ask(api, tree.user, "/combinations", wanted | {"mode": "stack", "name": "Kuz"})
    assert saved.status_code == 201, saved.text
    whole = saved.json()["dataset"]
    assert (whole["name"], whole["parent_id"]) == ("Kuz", None)
    assert [one["id"] for one in whole["combined_from"]] == [october, november]

    found = ask(api, tree.user, "/combinations/preview", {"datasets": [costs, whole["id"]]}).json()
    summary = found["summary"]
    assert (summary["mode"], summary["order"]) == ("lookup", [1, 0])
    body = {"datasets": [costs, whole["id"]], "name": "Foyda bilan"}
    body |= {key: summary[key] for key in ("mode", "order", "keys", "add")}
    made = ask(api, tree.user, "/combinations", body).json()["dataset"]

    desk = ask(api, tree.user, f"/datasets/{made['id']}/dashboard", {}).json()
    cards = {card["id"]: card["value"] for card in desk["cards"]}
    assert cards["sales"] == 42000
    assert cards["profit"] == 42000 - (3 * 3000 + 11000 + 5 * 2000)
    file = api.get(f"/api/v1/datasets/{made['id']}/file", headers=tree.user.headers)
    if file.status_code == 200:
        assert len(list(csv.reader(io.StringIO(file.content.decode("utf-8-sig"))))) == 6

    # It stays when what it was made from is deleted, and the others were never changed.
    assert api.delete(f"/api/v1/datasets/{october}", headers=tree.user.headers).status_code < 300
    kept = api.get(f"/api/v1/datasets/{whole['id']}", headers=tree.user.headers)
    assert kept.status_code == 200 and len(kept.json()["combined_from"]) == 2


def test_nobody_can_add_the_file_of_another(api, make_tree):  # noqa: F811
    mine, theirs = make_tree(), make_tree()
    (own,) = files(api, mine, OCTOBER)
    (other,) = files(api, theirs, NOVEMBER)
    for path, more in (("/preview", {}), ("", {"mode": "stack", "name": "x"})):
        body = {"datasets": [own, other]} | more
        assert ask(api, mine.user, f"/combinations{path}", body).status_code == 404
    assert ask(api, mine.user, "/combinations/preview", {"datasets": [own]}).status_code == 422
    twice = {"datasets": [own, own]}
    assert ask(api, mine.user, "/combinations/preview", twice).status_code == 422


def test_notes_about_days_are_kept_with_the_file_and_only_by_its_owner(api, make_tree):  # noqa: F811
    tree, stranger = make_tree(), make_tree()
    (own,) = files(api, tree, OCTOBER)
    notes = [
        {"first": "2026-10-03", "last": "2026-10-03", "text": " Yomg'ir "},
        {"first": "2026-10-01", "last": "2026-10-02", "text": "Ta'mirlash"},
    ]
    path = f"/datasets/{own}/day-notes"
    kept = ask(api, tree.user, path, {"notes": notes}, "put")
    assert [n["text"] for n in kept.json()["notes"]] == ["Ta'mirlash", "Yomg'ir"]
    desk = ask(api, tree.user, f"/datasets/{own}/dashboard", {}).json()
    assert desk["day_notes"] == kept.json()["notes"]

    assert ask(api, stranger.user, path, {"notes": []}, "put").status_code == 404
    wrong = {"first": "2026-10-03", "last": "2026-10-01", "text": "x"}
    assert ask(api, tree.user, path, {"notes": [wrong]}, "put").status_code == 422
    assert ask(api, tree.user, path, {"notes": []}, "put").json() == {"notes": []}


def test_only_the_api_can_say_what_a_file_was_made_from(api, make_tree):  # noqa: F811
    tree = make_tree()
    (own,) = files(api, tree, OCTOBER)
    for change in ({"combined_from": []}, {"day_notes": []}):
        refused = api.patch(f"/api/v1/datasets/{own}", json=change, headers=tree.user.headers)
        assert refused.status_code == 422
