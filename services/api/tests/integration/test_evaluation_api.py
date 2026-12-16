# ruff: noqa: F811, E501
"""Stored evaluation runs against the real database: who may read them, and that they stay."""

import uuid

import httpx2
import pytest
from helpers import SUPABASE_URL
from pg8000.exceptions import DatabaseError
from test_knowledge_api import team  # noqa: F401
from test_preview_api import api, cache_dir  # noqa: F401

from app.errors import KnowledgeRejected
from app.evaluation import runner, service
from app.knowledge import retrieval
from app.models import Principal

pytestmark = pytest.mark.integration

BASE = "/api/v1/evaluation"


@pytest.fixture
def stored(api, team, admin):
    """One small stored run by the first administrator, removed afterwards."""
    alice = team[0]
    done = service.run(suites={"planner"}, limit=4, label="integration")
    actor = Principal(user_id=uuid.UUID(alice.id))
    with api.app.state.database.session(actor) as db:
        run_id = str(service.store(db, actor, done))
    yield done, run_id
    admin.run("delete from public.evaluation_runs where created_by = :u", u=alice.id)


def test_an_administrator_reads_filters_and_compares_runs(api, team, stored):
    done, run_id = stored
    alice, bob, _ = team
    listed = api.get(f"{BASE}/runs", headers=bob.headers).json()
    assert run_id in [item["id"] for item in listed["items"]]
    one = api.get(f"{BASE}/runs/{run_id}", headers=alice.headers).json()
    assert one["passed"] == one["total"] == 4 and one["meta"]["digest"] == done["meta"]["digest"]
    assert one["summary"]["metrics"]["planner_validity"]["value"] == 1
    assert one["summary"]["metrics"]["intent_accuracy"]["value"] is None
    found = api.get(
        f"{BASE}/runs/{run_id}/results", params={"language": "uz"}, headers=alice.headers
    ).json()
    assert len(found) == 2 and {r["language"] for r in found} == {"uz"}
    assert (
        api.get(
            f"{BASE}/runs/{run_id}/results", params={"status": "not_passed"}, headers=alice.headers
        ).json()
        == []
    )
    same = api.get(
        f"{BASE}/compare", params={"base": run_id, "other": run_id}, headers=alice.headers
    ).json()
    assert same["compared"] == 4 and same["regressed"] == [] and same["differences"] == {}
    missing = api.get(f"{BASE}/runs/{uuid.uuid4()}", headers=alice.headers)
    assert missing.status_code == 404


def test_others_cannot_read_or_add_runs(api, team, stored):
    done, run_id = stored
    carol = team[2]
    for path in (f"{BASE}/runs", f"{BASE}/runs/{run_id}", f"{BASE}/runs/{run_id}/results"):
        assert api.get(path, headers=carol.headers).status_code == 403
        assert api.get(path).status_code == 401
    actor = Principal(user_id=uuid.UUID(carol.id))
    with pytest.raises(KnowledgeRejected), api.app.state.database.session(actor) as db:
        service.store(db, actor, done)
    # the browser's own Data API applies the same rules
    rows = httpx2.get(
        f"{SUPABASE_URL}/rest/v1/evaluation_runs?select=id", headers=carol.data_api_headers
    )
    assert rows.status_code == 200 and rows.json() == []
    denied = httpx2.post(
        f"{SUPABASE_URL}/rest/v1/evaluation_runs",
        json={"mode": "real"},
        headers=carol.data_api_headers,
    )
    assert denied.status_code in (401, 403)


def test_history_cannot_be_changed_even_by_the_api_role(api, team, stored):
    _, run_id = stored
    actor = Principal(user_id=uuid.UUID(team[0].id))
    for statement in (
        "update public.evaluation_runs set passed = 0 where id = :id",
        "delete from public.evaluation_results where run_id = :id",
    ):
        with pytest.raises(DatabaseError), api.app.state.database.session(actor) as db, db.writer():
            db.all(statement, id=run_id)


def test_only_approved_live_knowledge_is_evaluated_from_the_database(api, team):
    """The retrieval cases against what production would read: rejected and archived are absent."""
    from test_knowledge_api import BASE as KNOWLEDGE
    from test_knowledge_api import create, publish, source

    alice, bob, carol = team
    src = source(api, alice)
    live = publish(api, alice, bob, src["id"], slug="eval-live")
    gone = publish(api, alice, bob, src["id"], slug="eval-archived", title="Archived advice on skew",
                   body="Old wording about skewed medians.", summary="Old.")  # fmt: skip
    api.post(f"{KNOWLEDGE}/entries/{gone['entry']['id']}/archive", headers=alice.headers)
    draft = create(api, alice, src["id"], slug="eval-draft", title="Draft median idea",
                   body="A draft about skewed medians.", summary="Draft.").json()  # fmt: skip
    version = draft["versions"][0]["id"]
    api.post(f"{KNOWLEDGE}/versions/{version}/submit", headers=alice.headers)
    api.post(f"{KNOWLEDGE}/versions/{version}/reject", json={"note": "no"}, headers=bob.headers)
    with api.app.state.database.session(Principal(user_id=uuid.UUID(carol.id))) as db:
        corpus = retrieval.candidates(db)
    slugs = {c["slug"] for c in corpus}
    assert "eval-live" in slugs and not slugs & {"eval-archived", "eval-draft"}
    found = runner.retrieval.rank("median for skewed data", corpus, "en")
    assert any(f["version_id"] and str(f["entry_id"]) == live["entry"]["id"] for f in found)
