# ruff: noqa: F811, E501
"""What Phase 25 changed in how the API talks to the database, and what it costs a request.

The speed-up that matters most is that a request opens its transaction as the user in a single
round trip. These tests prove it did not weaken who a transaction runs as, and they pin how many
statements a request may send, so that a new query in a hot path is noticed.
"""

import json
import time
from types import SimpleNamespace
from uuid import UUID

import pytest
from helpers import API_DB_URL
from pg8000.native import Connection
from test_analyst_api import DATA, Model, ready, start, sum_by_city, use  # noqa: F401
from test_preview_api import api, cache_dir, preview, upload  # noqa: F401  (fixtures)

from app.db.database import IDLE_SECONDS, Database
from app.models import Principal

pytestmark = pytest.mark.integration


def as_user(user) -> Principal:
    return Principal(user_id=UUID(user.id))


def test_a_reused_connection_runs_each_transaction_as_the_right_user_and_only_then(make_user):
    first, second = make_user(), make_user()
    database = Database(API_DB_URL, max_size=1)  # one connection, so every session reuses it
    try:

        def who(db):
            return db.one(
                "select current_user as role, current_setting('request.jwt.claims', true) as claims,"
                " (select auth.uid()) as uid"
            )

        with database.session(as_user(first)) as db:
            a = who(db)
        with database.session(as_user(second)) as db:
            b = who(db)
        with pytest.raises(RuntimeError), database.session(as_user(first)) as db:
            assert who(db)["uid"] == UUID(first.id)
            raise RuntimeError("a failed request")
        with database.session(as_user(second)) as db:
            c = who(db)
        with database._transaction("begin") as plain:  # the same connection, outside a session
            after = plain.run("select current_user, current_setting('request.jwt.claims', true)")
    finally:
        database.close()

    assert (a["role"], a["uid"]) == ("authenticated", UUID(first.id))
    assert (b["role"], b["uid"]) == ("authenticated", UUID(second.id))
    assert (c["role"], c["uid"]) == ("authenticated", UUID(second.id))
    assert json.loads(a["claims"]) == {"sub": first.id, "role": "authenticated"}
    # Back to the API's own login, with no claims left over from the last user.
    assert after[0][0] == "dataanalix_api" and not after[0][1]


def test_a_reused_connection_still_shows_each_user_only_their_own_rows(api, make_tree):
    mine, theirs = make_tree(), make_tree()
    database = Database(API_DB_URL, max_size=1)
    try:
        for tree, other in ((mine, theirs), (theirs, mine), (mine, theirs)):
            with database.session(as_user(tree.user)) as db:
                seen = {row["id"] for row in db.all("select id from public.datasets")}
                assert {UUID(tree.dataset["id"])} == seen
                assert UUID(other.dataset["id"]) not in seen
                assert db.one("select count(*) as n from public.workspaces")["n"] == 1
    finally:
        database.close()


def test_a_connection_nobody_used_for_long_is_replaced_not_trusted(admin, monkeypatch):
    """A host that sleeps between requests can lose it without noticing, and would then wait."""
    clock = SimpleNamespace(now=1000.0)
    monkeypatch.setattr("app.db.database.time", SimpleNamespace(time=lambda: clock.now))
    database = Database(API_DB_URL)

    def server_process() -> int:
        with database.own_session() as db:
            return db.one("select pg_backend_pid() as pid")["pid"]

    def running(pid: int) -> int:
        return admin.run("select count(*) from pg_stat_activity where pid = :p", p=pid)[0][0]

    try:
        first = server_process()
        clock.now += IDLE_SECONDS
        assert server_process() == first
        clock.now += IDLE_SECONDS + 1
        assert server_process() != first
        for _ in range(100):
            if not running(first):
                break
            time.sleep(0.05)
        assert not running(first), "the old connection was left open"
    finally:
        database.close()


class Counting:
    """Counts the statements sent to the database while it is in place."""

    def __init__(self, monkeypatch):
        self.sent: list[str] = []
        real = Connection.run
        sent = self.sent

        def run(connection, sql, *args, **kwargs):
            sent.append(sql.split()[0].lower())
            return real(connection, sql, *args, **kwargs)

        monkeypatch.setattr(Connection, "run", run)

    def reset(self):
        self.sent.clear()


@pytest.mark.parametrize(
    ("path", "at_most"),
    [
        ("/api/v1/me", 3),
        ("/api/v1/workspaces", 3),
        ("/api/v1/projects", 3),
        ("/api/v1/datasets", 3),
        ("/api/v1/overview", 3),
        ("/api/v1/usage", 3),
        ("/api/v1/analysis-runs", 3),
    ],
)
def test_a_page_of_data_costs_three_statements_open_read_commit(
    api, make_tree, monkeypatch, path, at_most
):
    tree = make_tree()
    api.get(path, headers=tree.user.headers)  # warm: keys, connections
    count = Counting(monkeypatch)
    response = api.get(path, headers=tree.user.headers)
    assert response.status_code == 200, response.text
    assert len(count.sent) <= at_most, count.sent


def test_opening_a_session_is_one_statement_not_three(api, make_tree, monkeypatch):
    tree = make_tree()
    count = Counting(monkeypatch)
    database = api.app.state.database
    with database.session(as_user(tree.user)) as db:
        db.all("select 1")
    assert count.sent == ["begin;", "select", "commit"]


def test_the_analyst_asks_the_model_twice_for_an_answer_and_tells_it_little(
    api, make_tree, use, admin
):
    """No repeated or unneeded provider call, and a small prompt for a small table."""
    tree = make_tree()
    dataset = upload(api, tree, DATA)
    model = use(
        Model(
            plan=ready(sum_by_city()),
            explain={"answer": "Samarkand: 700.", "method": "Sum.", "assumptions": [],
                     "follow_ups": [], "domain_notes": []},
        )
    )  # fmt: skip
    response = start(api, tree, dataset["id"])
    assert response.status_code == 201, response.text
    assert [r.schema_name for r in model.seen] == ["analysis_plan", "explanation"]
    plan_prompt = sum(len(m.content) for m in model.seen[0].messages)
    explain_prompt = sum(len(m.content) for m in model.seen[1].messages)
    # About 6,200 and 3,600 characters on 2026-12-26, since the instructions tell how the owner of a
    # shop asks: a budget with room, to catch a prompt that grows without anyone deciding it should.
    assert plan_prompt < 7000 and explain_prompt < 4500, (plan_prompt, explain_prompt)
