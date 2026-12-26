# ruff: noqa: F811
"""Result verification against the real database, with a scripted model (no network, no paid call).

What is tested: every answer's numbers are checked again from the file by a verifier the model has
no part in, the outcome is recorded and traceable, and a result that cannot be checked is never
shown as verified.
"""

import json

import pytest
from dataanalix_engine import verification as engine_verification
from pg8000.exceptions import DatabaseError
from test_analyst_api import (  # noqa: F401  (fixtures and helpers)
    DATA,
    Model,
    explained,
    ready,
    runs,
    start,
    step,
    sum_by_city,
    use,
)
from test_planner_api import ask, reopened, run_plan, withplan
from test_preview_api import api, cache_dir, preview, upload  # noqa: F401

from app.verification import service as verifying

pytestmark = pytest.mark.integration


def trend():
    return step(
        "trend", title="Monthly", column=2, period="month", measures=[{"fn": "sum", "column": 1}]
    )


def ranking():
    return step("ranking", title="Top", column=0, measures=[{"fn": "sum", "column": 1}], limit=2)


def answered(api, tree, use, *steps, explain="ok"):
    dataset = upload(api, tree, DATA)
    model = use(Model(plan=withplan(ready(*steps)), explain=explained(explain)))
    body = start(api, tree, dataset["id"]).json()
    return dataset, model, body["conversation"]["id"], body["assistant"]["answer"]


def records(admin, dataset_id):
    return admin.run(
        "select status, reason, subject, plan_step, run_id, message_id, dataset_sha256,"
        " result_sha256, duration_ms from public.result_verifications where dataset_id = :d"
        " order by created_at, plan_step",
        d=dataset_id,
    )


def corrupt(admin, run_id, path, value):
    admin.run(
        "update public.analysis_runs set result = jsonb_set(result, cast(:p as text[]),"
        " cast(:v as jsonb)) where id = :id",
        p=path, v=json.dumps(value), id=run_id,
    )  # fmt: skip


# --- verified answers ----------------------------------------------------------------------


def test_every_result_is_checked_again_and_the_record_traces_it_to_run_dataset_and_message(
    api, admin, make_tree, use
):
    tree = make_tree()
    dataset, model, cid, answer = answered(
        api, tree, use, sum_by_city(), ranking(), trend(), explain="Samarkand leads with 700."
    )
    assert answer["verification_status"] == "verified"
    assert [s["verification"]["status"] for s in answer["steps"]] == ["verified"] * 3
    first = answer["steps"][0]["verification"]
    kinds = {c["kind"] for c in first["checks"]}
    assert kinds == {"lineage", "consistency", "recompute"}
    assert all(c["outcome"] == "passed" for c in first["checks"])
    assert first["run_id"] == answer["steps"][0]["run_id"]
    assert first["operation"] == "aggregate" and first["plan_step"] == 1
    assert first["verifier_version"] == engine_verification.VERSION
    assert len(first["dataset_sha256"]) == 64 and len(first["result_sha256"]) == 64

    stored = records(admin, dataset["id"])
    assert [r[0] for r in stored] == ["verified"] * 3 and [r[3] for r in stored] == [1, 2, 3]
    assert {str(r[4]) for r in stored} == {s["run_id"] for s in answer["steps"]}
    assert len({str(r[5]) for r in stored}) == 1  # all tied to the one answer message
    [[sha]] = admin.run("select content_sha256 from public.datasets where id = :d", d=dataset["id"])
    assert {r[6] for r in stored} == {sha}
    assert all(r[8] >= 0 for r in stored)

    # The same status when the conversation is opened again.
    again = reopened(api, tree.user, cid)["messages"][1]["answer"]
    assert again["verification_status"] == "verified"
    assert again["steps"][0]["verification"]["id"] == first["id"]


def test_the_model_neither_sets_the_status_nor_speaks_of_it(api, make_tree, use):
    tree = make_tree()
    _, model, _, answer = answered(api, tree, use, sum_by_city())
    request = model.calls("explanation")[0]
    assert "Never write that something was or was not checked" in request.messages[0].content
    assert "verif" not in request.messages[1].content
    # Whatever the text says, the status shown comes from the verifier.
    assert answer["steps"][0]["verification"]["status"] == "verified"


def test_a_model_that_claims_its_numbers_are_verified_changes_nothing(
    api, admin, make_tree, use, monkeypatch
):
    monkeypatch.setattr(engine_verification, "verify", _unavailable)
    tree = make_tree()
    _, _, _, answer = answered(
        api, tree, use, sum_by_city(), explain="All numbers are verified and confirmed."
    )
    assert answer["steps"][0]["verification"]["status"] == "unverified"
    assert answer["verification_status"] == "unverified"


def _unavailable(*args, **kwargs):
    raise RuntimeError("the verifier broke: SECRET_CELL")


def test_no_match_and_empty_results_are_verified_as_no_data_not_as_zero(api, make_tree, use):
    tree = make_tree()
    nothing = step(
        "summary",
        title="Above a million",
        columns=[1],
        filters=[{"column": 1, "op": "gt", "values": ["1000000"]}],
    )
    _, _, _, answer = answered(api, tree, use, nothing)
    assert answer["steps"][0]["empty"] is True
    assert answer["steps"][0]["verification"]["status"] == "verified"


def test_duplicate_counts_of_the_profile_are_verified_too(api, admin, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, b"a,b\n1,x\n1,x\n2,y\n")
    preview(api, tree.user, dataset["id"])
    for _ in range(100):  # the profile is computed once, in the background
        profile = api.get(f"/api/v1/datasets/{dataset['id']}/profile", headers=tree.user.headers)
        if profile.json()["status"] == "ready":
            break
    use(Model(plan=ready(step("duplicates", title="Duplicates")), explain=explained("One.")))
    answer = start(api, tree, dataset["id"]).json()["assistant"]["answer"]
    (duplicates,) = answer["steps"]
    assert duplicates["operation"] == "profile"
    assert duplicates["verification"]["status"] == "verified"
    assert duplicates["verification"]["run_id"] is None
    assert records(admin, dataset["id"])[0][:4] == ["verified", None, "profile", 1]


def test_a_reviewed_plan_is_verified_when_it_runs(api, admin, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    use(Model(plan=withplan(ready(sum_by_city())), explain=explained("ok")))
    first = start(api, tree, dataset["id"]).json()
    cid = first["conversation"]["id"]
    planned = ask(api, tree.user, cid, "again", review=True).json()["assistant"]
    assert planned["answer"]["status"] == "plan" and not planned["answer"]["steps"]
    done = run_plan(api, tree.user, cid, planned["id"]).json()["assistant"]["answer"]
    assert done["verification_status"] == "verified"
    assert done["steps"][0]["verification"]["plan_step"] == 1


# --- results that fail, or cannot be checked ---------------------------------------------------


def test_a_corrupted_result_fails_and_its_explanation_is_not_written(
    api, admin, make_tree, use, monkeypatch
):
    original = verifying.verify_run

    def corrupted_first(database, principal, cache, build, dataset, run_id, **kwargs):
        corrupt(admin, run_id, ["data", "totals", "0"], 999999)
        return original(database, principal, cache, build, dataset, run_id, **kwargs)

    monkeypatch.setattr(verifying, "verify_run", corrupted_first)
    tree = make_tree()
    _, model, cid, answer = answered(api, tree, use, sum_by_city())
    (calculated,) = answer["steps"]
    assert calculated["verification"]["status"] == "failed"
    assert answer["verification_status"] == "failed"
    assert answer["explanation"] is None and answer["explanation_state"] == "blocked"
    assert model.calls("explanation") == []  # numbers that failed are never sent to be explained
    bad = [c for c in calculated["verification"]["checks"] if c["outcome"] == "failed"]
    assert bad and bad[0]["mismatches"][0]["path"] == "totals[0]"
    assert (
        bad[0]["mismatches"][0]["expected"] == 1600 and bad[0]["mismatches"][0]["actual"] == 999999
    )


def test_a_result_changed_after_it_was_verified_is_shown_as_failed(api, admin, make_tree, use):
    tree = make_tree()
    dataset, _, cid, answer = answered(api, tree, use, sum_by_city())
    run_id = answer["steps"][0]["run_id"]
    corrupt(admin, run_id, ["data", "totals", "0"], 5)  # after the check, in the database
    shown = reopened(api, tree.user, cid)["messages"][1]["answer"]
    assert shown["verification_status"] == "failed"
    verification = shown["steps"][0]["verification"]
    assert verification["status"] == "failed" and verification["changed_since"] is True
    assert verification["reason"] == "result_changed_since_verification"
    assert records(admin, dataset["id"])[0][0] == "verified"  # the old record is left as it was
    listed = api.get(f"/api/v1/analysis-runs/{run_id}/verifications", headers=tree.user.headers)
    assert listed.json()["items"][0]["changed_since"] is True


def test_verifying_again_catches_a_changed_stored_result_and_keeps_the_history(
    api, admin, make_tree, use
):
    tree = make_tree()
    dataset, _, _, answer = answered(api, tree, use, sum_by_city())
    run_id = answer["steps"][0]["run_id"]
    corrupt(admin, run_id, ["data", "groups", "0", "values", "0"], 1)
    response = api.post(f"/api/v1/analysis-runs/{run_id}/verify", headers=tree.user.headers)
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "failed" and response.json()["reason"] == "mismatch"
    items = api.get(
        f"/api/v1/analysis-runs/{run_id}/verifications", headers=tree.user.headers
    ).json()["items"]
    assert [i["status"] for i in items] == ["failed", "verified"]  # newest first, nothing lost
    assert [r[0] for r in records(admin, dataset["id"])] == ["verified", "failed"]


def test_verifying_again_a_correct_run_is_verified_and_changes_nothing_else(
    api, admin, make_tree, use
):
    tree = make_tree()
    dataset, _, _, answer = answered(api, tree, use, sum_by_city())
    run_id = answer["steps"][0]["run_id"]
    before = admin.run(
        "select (select content_sha256 from public.datasets where id = :d),"
        " (select result::text from public.analysis_runs where id = :r),"
        " (select count(*) from public.analysis_runs where dataset_id = :d)",
        d=dataset["id"], r=run_id,
    )  # fmt: skip
    response = api.post(f"/api/v1/analysis-runs/{run_id}/verify", headers=tree.user.headers)
    assert response.json()["status"] == "verified"
    after = admin.run(
        "select (select content_sha256 from public.datasets where id = :d),"
        " (select result::text from public.analysis_runs where id = :r),"
        " (select count(*) from public.analysis_runs where dataset_id = :d)",
        d=dataset["id"], r=run_id,
    )  # fmt: skip
    assert before == after  # verifying never edits a dataset or a run, nor adds one


def test_tampered_plan_or_run_metadata_fails_the_lineage_check(
    api, admin, make_tree, use, monkeypatch
):
    original = verifying.verify_run

    def other_filter(database, principal, cache, build, dataset, run_id, **kwargs):
        admin.run(
            "update public.analysis_runs set parameters = jsonb_set(parameters, '{filters}',"
            ' \'[{"column": 0, "op": "eq", "values": ["Tashkent"]}]\'::jsonb)'
            " where id = :id",
            id=run_id,
        )
        return original(database, principal, cache, build, dataset, run_id, **kwargs)

    monkeypatch.setattr(verifying, "verify_run", other_filter)
    tree = make_tree()
    _, _, _, answer = answered(api, tree, use, sum_by_city())
    verification = answer["steps"][0]["verification"]
    assert verification["status"] == "failed" and verification["reason"] == "plan_run_mismatch"
    assert [c["name"] for c in verification["checks"] if c["outcome"] == "failed"] == [
        "plan_matches_run"
    ]
    assert not any(c["kind"] == "recompute" for c in verification["checks"])


def test_a_dataset_that_is_no_longer_the_one_the_run_used_fails(api, admin, make_tree, use):
    tree = make_tree()
    dataset, _, _, answer = answered(api, tree, use, sum_by_city())
    run_id = answer["steps"][0]["run_id"]
    admin.run(
        "update public.datasets set content_sha256 = repeat('b', 64) where id = :d",
        d=dataset["id"],
    )
    response = api.post(f"/api/v1/analysis-runs/{run_id}/verify", headers=tree.user.headers)
    assert response.status_code == 201
    assert response.json()["status"] == "failed" and response.json()["reason"] == "dataset_changed"


def test_an_operation_without_a_second_implementation_is_unverified(api, admin, make_tree, use):
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    preview(api, tree.user, dataset["id"])
    made = api.post(
        f"/api/v1/datasets/{dataset['id']}/analysis",
        json={"operation": "outliers", "column": 1}, headers=tree.user.headers,
    )  # fmt: skip
    assert made.status_code == 200 and made.json()["status"] == "succeeded", made.text
    response = api.post(
        f"/api/v1/analysis-runs/{made.json()['run_id']}/verify", headers=tree.user.headers
    )
    assert response.status_code == 201
    assert response.json()["status"] == "unverified"
    assert response.json()["reason"] == "unsupported_operation"
    assert all(
        c["outcome"] != "passed" for c in response.json()["checks"] if c["kind"] == "recompute"
    )


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ("too_large", "too_large"),
        ("timeout", "timeout"),
        ("busy", "busy"),
        ("broken", "verification_error"),
    ],
)
def test_when_the_check_cannot_be_carried_out_the_result_stays_unverified(
    api, admin, make_tree, use, monkeypatch, change, reason
):
    if change == "too_large":
        monkeypatch.setattr(
            verifying, "limits", lambda seconds: engine_verification.Limits(max_cells=3)
        )
    elif change == "timeout":
        monkeypatch.setattr(
            verifying, "limits", lambda seconds: engine_verification.Limits(seconds=-1)
        )
    elif change == "busy":
        monkeypatch.setattr(verifying, "_slots", _Full())
    else:
        monkeypatch.setattr(engine_verification, "verify", _unavailable)
    tree = make_tree()
    dataset, model, _, answer = answered(api, tree, use, sum_by_city())
    verification = answer["steps"][0]["verification"]
    assert verification["status"] == "unverified" and verification["reason"] == reason
    assert answer["verification_status"] == "unverified"
    # Explained all the same. The page says that it was not checked, and the model does not.
    assert answer["explanation_state"] == "written"
    assert "verif" not in model.calls("explanation")[0].messages[1].content
    assert [r[0] for r in records(admin, dataset["id"])] == ["unverified"]


class _Full:
    def acquire(self, blocking=True):
        return False

    def release(self):
        raise AssertionError("never acquired")


def test_a_failure_of_the_verifier_does_not_log_cell_values(
    api, make_tree, use, monkeypatch, caplog
):
    monkeypatch.setattr(engine_verification, "verify", _unavailable)
    tree = make_tree()
    answered(api, tree, use, sum_by_city())
    assert "SECRET_CELL" not in caplog.text
    assert "RuntimeError" in caplog.text


def test_an_older_answer_without_a_record_is_never_shown_as_verified(api, admin, make_tree, use):
    tree = make_tree()
    dataset, _, cid, _ = answered(api, tree, use, sum_by_city())
    admin.run("delete from public.result_verifications where dataset_id = :d", d=dataset["id"])
    shown = reopened(api, tree.user, cid)["messages"][1]["answer"]
    assert shown["steps"][0]["verification"] is None
    assert shown["verification_status"] == "unverified"


def test_a_run_that_could_not_be_saved_to_the_history_cannot_be_traced(
    api, admin, make_tree, use, monkeypatch
):
    monkeypatch.setattr("app.analysis.service._record", lambda *args: None)
    tree = make_tree()
    _, _, _, answer = answered(api, tree, use, sum_by_city())
    verification = answer["steps"][0]["verification"]
    assert verification["status"] == "unverified" and verification["reason"] == "run_not_recorded"


def test_a_mixed_answer_is_only_partly_verified(api, make_tree, use, monkeypatch):
    original = verifying.verify_run
    calls = []

    def first_unavailable(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            monkeypatch.setattr(
                verifying, "limits", lambda s: engine_verification.Limits(max_cells=3)
            )
        else:
            monkeypatch.setattr(verifying, "limits", lambda s: engine_verification.Limits())
        return original(*args, **kwargs)

    monkeypatch.setattr(verifying, "verify_run", first_unavailable)
    tree = make_tree()
    _, _, _, answer = answered(api, tree, use, sum_by_city(), trend())
    assert [s["verification"]["status"] for s in answer["steps"]] == ["unverified", "verified"]
    assert answer["verification_status"] == "partially_verified"


# --- who may verify, and what a record can be ---------------------------------------------------


def test_only_the_owner_can_verify_or_read_verifications(api, make_tree, use):
    tree, other = make_tree(), make_tree()
    _, _, _, answer = answered(api, tree, use, sum_by_city())
    run_id = answer["steps"][0]["run_id"]
    for call in (
        lambda h: api.post(f"/api/v1/analysis-runs/{run_id}/verify", headers=h),
        lambda h: api.get(f"/api/v1/analysis-runs/{run_id}/verifications", headers=h),
    ):
        assert call(other.user.headers).status_code == 404
        assert call({}).status_code == 401


def test_a_record_cannot_be_changed_by_anyone_not_even_to_look_better(admin, api, make_tree, use):
    tree = make_tree()
    dataset, _, _, _ = answered(api, tree, use, sum_by_city())
    with pytest.raises(DatabaseError) as raised:
        admin.run("update public.result_verifications set status = 'failed'")
    assert "cannot be changed" in str(raised.value)


def test_deleting_the_conversation_keeps_the_record_without_the_message(api, admin, make_tree, use):
    tree = make_tree()
    dataset, _, cid, _ = answered(api, tree, use, sum_by_city())
    assert api.delete(f"/api/v1/conversations/{cid}", headers=tree.user.headers).status_code == 204
    (kept,) = records(admin, dataset["id"])
    assert kept[0] == "verified" and kept[5] is None and kept[4] is not None


def test_the_record_holds_no_rows_or_labels_from_the_file(api, admin, make_tree, use, monkeypatch):
    tree = make_tree()
    corrupted = {"done": False}

    original = verifying.verify_run

    def corrupt_once(database, principal, cache, build, dataset, run_id, **kwargs):
        if not corrupted["done"]:
            corrupted["done"] = True
            corrupt(admin, run_id, ["data", "groups", "0", "values", "0"], 1)
        return original(database, principal, cache, build, dataset, run_id, **kwargs)

    monkeypatch.setattr(verifying, "verify_run", corrupt_once)
    dataset, _, _, _ = answered(api, tree, use, sum_by_city())
    [[checks]] = admin.run(
        "select checks::text from public.result_verifications where dataset_id = :d",
        d=dataset["id"],
    )
    for cell in ("Tashkent", "Samarkand", "SECRET_CELL", "Bukhara"):
        assert cell not in checks  # only paths and numbers, never labels or rows


def test_runs_listing_and_runs_are_unchanged_by_verification(api, make_tree, use):
    tree = make_tree()
    dataset, _, _, _ = answered(api, tree, use, sum_by_city(), trend())
    assert len(runs(api, tree.user, dataset["id"])) == 2  # verifying added no history entries
