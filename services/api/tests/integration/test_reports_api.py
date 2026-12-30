# ruff: noqa: F811
"""Reports against the real local database and Storage, with a scripted model (no network).

What is tested: a shop's CSV becomes a PDF and an Excel report in every language; every number
carries the status the independent verifier recorded and nothing unverified reads as verified;
earlier calculations are reused instead of repeated; no row of the file reaches a report; only
the owner can make, read, download or delete one; failures leave nothing behind.
"""

import io
import json
from datetime import date, timedelta

import httpx2
import pytest
from dataanalix_engine import analytics
from helpers import SUPABASE_URL
from openpyxl import Workbook, load_workbook
from pg8000.exceptions import DatabaseError
from test_analyst_api import (
    Model,  # noqa: F401
    use,  # noqa: F401  (fixture)
)
from test_dashboard_api import desk
from test_preview_api import api, cache_dir, preview, upload  # noqa: F401  (fixtures)

from app.ai.base import AIUnavailable
from app.reports import service as reports
from app.uploads.storage import Storage, StorageError
from app.verification import service as verifying

pytestmark = pytest.mark.integration

DATA = (
    b"sold_on,product,city,qty,revenue,note\n"
    b"2026-01-05,Apple,Tashkent,1,100,SECRET-NOTE-ONE\n"
    b"2026-01-20,Banana,Tashkent,2,200,SECRET-NOTE-TWO\n"
    b"2026-02-03,Apple,Samarkand,3,300,SECRET-NOTE-THREE\n"
    b"2026-02-10,Cherry,Samarkand,4,400,SECRET-NOTE-FOUR\n"
    b"2026-03-11,Apple,Bukhara,5,500,SECRET-NOTE-FIVE\n"
    b"2026-03-12,Banana,Bukhara,6,600,SECRET-NOTE-SIX\n"
    b"2026-03-12,Banana,Bukhara,6,600,SECRET-NOTE-SIX\n"
)


@pytest.fixture
def shop(api, make_tree):
    tree = make_tree()
    dataset = upload(api, tree, DATA, name="shop.csv")
    preview(api, tree.user, dataset["id"])
    return tree, dataset["id"]


def make(api, tree, dataset, **body):
    return api.post(
        f"/api/v1/datasets/{dataset}/reports",
        json={"language": "en"} | body,
        headers=tree.user.headers,
    )


def made(api, tree, dataset, **body):
    response = make(api, tree, dataset, **body)
    assert response.status_code == 201, response.text
    return response.json()


def section(report, sid):
    return next(s for s in report["content"]["sections"] if s["id"] == sid)


def fetch(api, tree, report_id, form="pdf", user=None):
    return api.get(
        f"/api/v1/reports/{report_id}/file", params={"format": form},
        headers=(user or tree.user).headers,
    )  # fmt: skip


def run_count(admin, dataset):
    return admin.run("select count(*) from public.analysis_runs where dataset_id = :d", d=dataset)[
        0
    ][0]


# --- making a sales report from a plain file --------------------------------------------------


def test_a_shops_csv_becomes_a_verified_sales_report_in_pdf_and_excel(api, shop):
    tree, dataset = shop
    report = made(api, tree, dataset, title="December sales")
    content = report["content"]
    assert report["status"] == "ready" and report["kind"] == "sales"
    assert report["title"] == "December sales" and report["language"] == "en"
    assert content["columns_used"] == {
        "date": "sold_on", "amount": "revenue", "product": "product", "category": None,
        "location": "city", "quantity": "qty",
    }  # fmt: skip
    assert "columns_guessed" in content["limitations"]
    states = {
        s["id"]: (s["state"], s.get("verification", {}).get("status")) for s in content["sections"]
    }
    assert states["overview"] == ("ok", "verified")
    assert states["trend"] == ("ok", "verified") and states["products"] == ("ok", "verified")
    assert states["locations"] == ("ok", "verified")
    assert report["verification_status"] == content["verification"]["overall"]
    overview = section(report, "overview")["view"]["columns"][0]
    assert (overview["sum"], overview["count"]) == (2700, 7)  # as the engine calculated
    assert {f["code"] for f in content["findings"]} >= {"total", "top_item"}
    # Six days in ten weeks: this file does not tell what a day brings.
    assert "daily" not in states and "average_day" not in str(content["findings"])

    pdf = fetch(api, tree, report["id"], "pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.headers["x-content-type-options"] == "nosniff"
    assert "no-store" in pdf.headers["cache-control"]
    assert "attachment" in pdf.headers["content-disposition"]
    assert len(pdf.content) == report["pdf_bytes"]
    book = load_workbook(io.BytesIO(fetch(api, tree, report["id"], "xlsx").content))
    assert book.sheetnames[0] == "In short" and "How calculated" in book.sheetnames


@pytest.mark.parametrize(
    ("language", "first_sheet", "checked", "said"),
    [
        ("uz", "Qisqasi", "Tekshirildi", "2026-yil 5-yanvar – 12-mart (butun fayl)"),
        ("ru", "Коротко", "Проверено", "5 января – 12 марта 2026 (весь файл)"),
    ],
)
def test_the_report_can_be_made_in_the_owners_language(
    api, shop, language, first_sheet, checked, said
):
    tree, dataset = shop
    report = made(api, tree, dataset, language=language)
    assert report["language"] == language
    book = load_workbook(io.BytesIO(fetch(api, tree, report["id"], "xlsx").content))
    assert book.sheetnames[0] == first_sheet
    cells = [c.value for sheet in book for row in sheet.iter_rows() for c in row]
    assert checked in cells
    assert fetch(api, tree, report["id"], "pdf").content.startswith(b"%PDF-")
    detail = api.get(f"/api/v1/reports/{report['id']}", headers=tree.user.headers).json()
    assert detail["outline"]["days"] == said


# --- a report about chosen days ---------------------------------------------------------------


def test_a_month_can_be_reported_beside_the_month_before_it(api, make_tree):
    tree = make_tree()
    # The shop of the other tests, begun on the second of January: a day off is not a lack.
    dataset = upload(api, tree, DATA.replace(b"2026-01-05", b"2026-01-02"), name="shop.csv")["id"]
    february = {"first": "2026-02-01", "last": "2026-02-28"}
    report = made(api, tree, dataset, **february)
    content = report["content"]
    assert section(report, "overview")["view"]["columns"][0]["sum"] == 700  # 300 and 400
    before = section(report, "before")
    assert before["verification"]["status"] == "verified"
    assert {k: before["view"][k] for k in ("first", "last", "value", "now", "percent")} == {
        "first": "2026-01-01", "last": "2026-01-31", "value": 300, "now": 700,
        "percent": pytest.approx(133.3333, abs=0.001),
    }  # fmt: skip
    assert content["days"] == february | {"whole": False}
    assert "Bukhara" not in json.dumps(content)  # sold in only in March

    detail = api.get(f"/api/v1/reports/{report['id']}", headers=tree.user.headers).json()
    assert detail["outline"]["days"] == "February 2026"
    told = {s["id"]: s["before"] for s in detail["outline"]["sections"]}
    assert told["before"] == "January 2026" and set(told.values()) == {None, "January 2026"}

    # January has no whole month before it in this file: nothing is compared.
    first = made(api, tree, dataset, first="2026-01-01", last="2026-01-31")
    assert "before" not in {s["id"] for s in first["content"]["sections"]}


def test_a_month_is_not_compared_with_a_part_of_one(api, shop):
    tree, dataset = shop  # its first day is the fifth of January
    report = made(api, tree, dataset, first="2026-02-01", last="2026-02-28")
    assert "before" not in {s["id"] for s in report["content"]["sections"]}


def test_days_that_the_file_does_not_have_are_refused(api, shop):
    tree, dataset = shop

    def code(tree, dataset, **body):
        response = make(api, tree, dataset, **body)
        return response.status_code, response.json()["error"]["code"]

    assert code(tree, dataset, first="2027-01-01", last="2027-01-31") == (422, "report_no_rows")
    assert code(tree, dataset, first="2026-02-11", last="2026-02-12") == (422, "report_no_rows")
    assert code(tree, dataset, first="2026-02-01") == (422, "validation_error")
    assert code(tree, dataset, first="2026-02-02", last="2026-02-01")[1] == "validation_error"
    days = {"first": "2026-02-01", "last": "2026-02-28"}
    assert code(tree, dataset, columns={"date": None}, **days) == (422, "report_no_dates")
    guess = api.get(f"/api/v1/datasets/{dataset}/report-columns", headers=tree.user.headers).json()
    assert guess["days"] == {"first": "2026-01-05", "last": "2026-03-12"}


def test_the_first_report_of_a_new_file_lacks_nothing(api, make_tree, admin):
    """Nobody has looked at its columns yet, so nothing is known of them beforehand."""
    tree = make_tree()
    dataset = upload(api, tree, DATA, name="new.csv")["id"]
    guess = None
    while guess is None or guess["status"] == "preparing":
        guess = columns_of(api, tree, dataset)
    assert guess["days"] == {"first": "2026-01-05", "last": "2026-03-12"}
    stored = "select count(*) from public.dataset_profiles where dataset_id = :d"
    assert admin.run(stored, d=dataset)[0][0] == 0
    report = made(api, tree, dataset)
    assert section(report, "quality")["view"]["duplicate_rows"] == 1  # the last row, twice
    assert "no_profile" not in report["content"]["limitations"]
    assert admin.run(stored, d=dataset)[0][0] == 1  # and it is there for the assistant


def test_no_row_of_the_file_reaches_the_report(api, shop):
    tree, dataset = shop
    report = made(api, tree, dataset)
    everything = json.dumps(report)
    book = load_workbook(io.BytesIO(fetch(api, tree, report["id"], "xlsx").content))
    everything += " ".join(
        str(c.value) for sheet in book for row in sheet.iter_rows() for c in row if c.value
    )
    assert "SECRET-NOTE" not in everything  # a column that is not used is not shown
    assert "rows" not in {s["operation"] for s in report["content"]["sections"]}
    # Only labels of the columns the report is about, never one record.
    assert "2026-03-12,Banana" not in everything


def test_the_columns_a_report_would_use_can_be_seen_and_changed(api, shop):
    tree, dataset = shop
    guess = api.get(f"/api/v1/datasets/{dataset}/report-columns", headers=tree.user.headers).json()
    assert guess["status"] == "ready" and len(guess["columns"]) == 6
    assert guess["detected"]["amount"] == 4 and guess["detected"]["location"] == 2
    # The shop owner says the amount is the quantity column instead.
    report = made(api, tree, dataset, columns={"amount": 3})
    assert report["content"]["columns_used"]["amount"] == "qty"
    assert "columns_guessed" not in report["content"]["limitations"]


def test_a_second_report_reuses_calculations_instead_of_repeating_them(api, admin, shop):
    tree, dataset = shop
    first = made(api, tree, dataset)
    assert first["content"]["calculation"]["calculated"] > 0
    runs_after_first = run_count(admin, dataset)
    checks = admin.run(
        "select count(*) from public.result_verifications where dataset_id = :d", d=dataset
    )[0][0]
    second = made(api, tree, dataset)
    assert second["content"]["calculation"] == {
        "calculated": 0, "reused": first["content"]["calculation"]["calculated"],
    }  # fmt: skip
    assert run_count(admin, dataset) == runs_after_first  # nothing was calculated again
    assert (
        admin.run(
            "select count(*) from public.result_verifications where dataset_id = :d", d=dataset
        )[0][0]
        <= checks + 1
    )  # only the cheap duplicate-row check is repeated
    assert section(second, "overview")["run_id"] == section(first, "overview")["run_id"]
    assert section(second, "overview")["verification"]["status"] == "verified"
    assert second["id"] != first["id"]


def test_results_from_a_time_when_files_were_read_differently_are_not_reused(api, admin, shop):
    tree, dataset = shop
    first = made(api, tree, dataset)["content"]["calculation"]
    # The same engine, and older rules for reading files: the sheet may have held other numbers.
    admin.run(
        "update public.analysis_runs set operation_version = :version where dataset_id = :d",
        version=f"{analytics.VERSION}.1", d=dataset,
    )  # fmt: skip
    assert made(api, tree, dataset)["content"]["calculation"] == first


# --- verification: nothing unverified reads as verified ---------------------------------------


def test_a_stored_result_that_was_changed_is_not_reused_and_its_numbers_are_withheld(
    api, admin, shop
):
    tree, dataset = shop
    first = made(api, tree, dataset)
    run_id = section(first, "products")["run_id"]
    admin.run(
        "update public.analysis_runs set result = jsonb_set(result, '{data,total}', '99999')"
        " where id = :id",
        id=run_id,
    )
    second = made(api, tree, dataset)
    products = section(second, "products")
    assert products["state"] == "withheld" and products["verification"]["status"] == "failed"
    assert "view" not in products  # the numbers are not carried into the report
    assert "99999" not in json.dumps(second["content"])
    assert second["verification_status"] == "failed"
    assert all(f["section"] != "products" for f in second["content"]["findings"])
    assert section(second, "overview")["verification"]["status"] == "verified"  # others stand
    # The PDF and the Excel file say the same thing.
    book = load_workbook(io.BytesIO(fetch(api, tree, second["id"], "xlsx").content))
    cells = [c.value for sheet in book for row in sheet.iter_rows() for c in row]
    assert "Did not pass the check" in cells and "99999" not in map(str, cells)


def test_numbers_that_could_not_be_checked_are_labelled_unverified(api, shop):
    tree, dataset = shop
    verifying._slots.acquire()  # the checker is busy: every check is `unverified: busy`
    verifying._slots.acquire()
    try:
        report = made(api, tree, dataset)
    finally:
        verifying._slots.release()
        verifying._slots.release()
    statuses = {
        s["verification"]["status"] for s in report["content"]["sections"] if "verification" in s
    }
    assert statuses == {"unverified"}
    assert report["verification_status"] == "unverified"
    assert report["content"]["findings"] == []  # nothing rests on an unchecked number
    # A busy checker is not a reason to trust the record later: it is checked again.
    later = made(api, tree, dataset)
    assert later["verification_status"] == "verified"


# --- the AI text ------------------------------------------------------------------------------


def test_ai_text_is_off_unless_asked_and_marked_when_present(api, shop, use):
    tree, dataset = shop
    model = use(
        Model(explain=lambda request: {
            "summary": "Total sales were 2700 over 7 records.",
            "recommendations": ["Check the product with the lowest sales."],
            "caveats": ["Periods at the ends may be partial."],
        })
    )  # fmt: skip
    plain_report = made(api, tree, dataset)
    assert plain_report["ai_state"] == "off" and not model.seen

    asked = made(api, tree, dataset, include_ai=True)
    assert asked["ai_state"] == "written" and asked["content"]["ai"]["state"] == "written"
    assert "2700" in asked["content"]["ai"]["summary"]
    assert "ai_numbers" in asked["content"]["limitations"]
    sent = model.seen[0]
    assert sent.schema_name == "report_summary"
    assert "never call anything verified" in sent.messages[0].content.lower()
    assert "SECRET-NOTE" not in sent.messages[1].content  # no rows reach the provider
    assert '"status": "verified"' in sent.messages[1].content


def test_ai_text_with_an_invented_number_is_withheld_and_the_report_is_still_made(api, shop, use):
    tree, dataset = shop
    use(Model(explain={"summary": "Sales will reach 987654 next year.",
                       "recommendations": [], "caveats": []}))  # fmt: skip
    report = made(api, tree, dataset, include_ai=True)
    assert report["ai_state"] == "withheld" and "summary" not in report["content"]["ai"]
    assert report["status"] == "ready" and report["verification_status"] == "verified"


def test_a_failing_provider_does_not_stop_the_report(api, shop, use):
    tree, dataset = shop
    use(Model(explain=AIUnavailable()))
    report = made(api, tree, dataset, include_ai=True)
    assert report["ai_state"] == "unavailable" and report["status"] == "ready"


def test_results_are_not_sent_when_the_operator_turned_sending_off(api, shop, use):
    tree, dataset = shop
    model = use(Model(explain={"summary": "x", "recommendations": [], "caveats": []}))
    api.app.state.settings.ai_explain_results = False
    try:
        report = made(api, tree, dataset, include_ai=True)
    finally:
        api.app.state.settings.ai_explain_results = True
    assert report["content"]["ai"]["state"] == "disabled" and not model.seen


def test_the_provider_is_never_given_numbers_that_failed_verification(api, admin, shop, use):
    tree, dataset = shop
    first = made(api, tree, dataset)
    run_id = section(first, "products")["run_id"]
    admin.run(
        "update public.analysis_runs set result = jsonb_set(result, '{data,total}', '99999')"
        " where id = :id",
        id=run_id,
    )
    model = use(Model(explain={"summary": "x", "recommendations": [], "caveats": []}))
    made(api, tree, dataset, include_ai=True)
    assert "99999" not in model.seen[0].messages[1].content


# --- reports of chosen calculations -----------------------------------------------------------


def analysis(api, tree, dataset, **body):
    response = api.post(
        f"/api/v1/datasets/{dataset}/analysis", json=body, headers=tree.user.headers
    )
    assert response.status_code == 200, response.text
    return response.json()["run_id"]


def test_a_report_can_be_made_from_chosen_calculations_of_the_history(api, shop):
    tree, dataset = shop
    ranked = analysis(api, tree, dataset, operation="ranking", category=2,
                      measure={"fn": "sum", "column": 4}, n=2)  # fmt: skip
    report = made(api, tree, dataset, kind="runs", run_ids=[ranked])
    [only] = report["content"]["sections"]
    assert only["run_id"] == ranked and only["state"] == "ok" and only["reused"] is True
    assert only["verification"]["status"] == "verified"
    assert report["content"]["findings"] == []
    assert fetch(api, tree, report["id"]).content.startswith(b"%PDF-")


def test_a_report_of_calculations_refuses_what_it_should_not_carry(api, make_user, shop):
    tree, dataset = shop
    rows = analysis(api, tree, dataset, operation="rows", columns=[0, 1], limit=5)
    refused = make(api, tree, dataset, kind="runs", run_ids=[rows])
    assert (
        refused.status_code == 422 and refused.json()["error"]["code"] == "report_unsupported_run"
    )
    # Someone else's run, a run that does not exist: the same answer, nothing revealed.
    from uuid import uuid4

    for ids in ([str(uuid4())], [rows, str(uuid4())]):
        response = make(api, tree, dataset, kind="runs", run_ids=ids)
        assert response.json()["error"]["code"] in ("report_bad_runs", "report_unsupported_run")
    assert make(api, tree, dataset, kind="runs").status_code == 422
    assert make(api, tree, dataset, kind="sales", run_ids=[rows]).status_code == 422


def test_personal_looking_columns_need_a_confirmation(api, make_tree):
    tree = make_tree()
    data = (
        b"day,email,city,revenue\n2026-01-01,a@x.test,Tashkent,10\n2026-01-02,b@x.test,Bukhara,20\n"
    )
    dataset = upload(api, tree, data, name="people.csv")["id"]
    preview(api, tree.user, dataset)
    refused = make(api, tree, dataset, columns={"product": 1})
    assert refused.status_code == 422
    assert refused.json()["error"]["code"] == "report_sensitive_column"
    allowed = make(api, tree, dataset, columns={"product": 1}, allow_sensitive=True)
    assert allowed.status_code == 201


# --- requests that cannot be served -----------------------------------------------------------


def test_bad_requests_are_refused_with_a_reason(api, make_tree, shop):
    tree, dataset = shop

    def code(**body):
        response = make(api, tree, dataset, **body)
        return response.status_code, response.json()["error"]["code"]

    assert code(columns={"amount": 1}) == (422, "report_bad_columns")  # text is not an amount
    assert code(columns={"date": 1}) == (422, "report_bad_columns")
    assert code(columns={"amount": 99}) == (422, "report_bad_columns")
    assert code(sheet=5) == (422, "report_bad_columns")
    assert code(language="de")[1] == "validation_error"
    assert code(title="x" * 121)[1] == "validation_error"
    assert code(status="ready")[1] == "validation_error"  # a client cannot set the status
    assert code(verification_status="verified")[1] == "validation_error"
    words = make_tree()
    only_text = upload(api, words, b"a,b\nx,y\nz,w\n", name="words.csv")["id"]
    preview(api, words.user, only_text)
    response = make(api, words, only_text)
    assert response.json()["error"]["code"] == "report_no_amount_column"


def test_a_report_that_is_too_slow_skips_the_rest_and_says_so(api, shop, monkeypatch):
    tree, dataset = shop
    calls = {"n": 0}

    class Budget:
        def __init__(self, seconds):
            pass

        @property
        def over(self):
            calls["n"] += 1
            return calls["n"] > 3

        def left(self):
            return 0 if self.over else 1

    monkeypatch.setattr(reports.collect, "Budget", Budget)
    report = made(api, tree, dataset)
    states = [s["state"] for s in report["content"]["sections"]]
    assert states.count("skipped") >= 3 and "ok" in states
    skipped = next(s for s in report["content"]["sections"] if s["state"] == "skipped")
    assert skipped["reason"] == "report_time_limit"
    assert fetch(api, tree, report["id"]).content.startswith(b"%PDF-")


def test_too_many_reports_at_once_are_turned_away(api, shop, monkeypatch):
    tree, dataset = shop
    monkeypatch.setattr(reports, "QUEUE_SECONDS", 0)
    reports._slots.acquire()
    reports._slots.acquire()
    try:
        response = make(api, tree, dataset)
    finally:
        reports._slots.release()
        reports._slots.release()
    assert response.status_code == 503 and response.json()["error"]["code"] == "report_busy"


# --- failures leave nothing behind ------------------------------------------------------------


def leftovers(admin, user_id):
    return (
        admin.run("select count(*) from public.reports where owner_id = :u", u=user_id)[0][0],
        admin.run(
            "select count(*) from storage.objects where bucket_id = 'reports' and name like :p",
            p=f"{user_id}/%",
        )[0][0],
    )


def test_a_failure_while_rendering_leaves_no_report_and_no_file(api, admin, shop, monkeypatch):
    tree, dataset = shop

    def broken(*args, **kwargs):
        raise RuntimeError("renderer broke")

    monkeypatch.setattr(reports.pdf, "render", broken)
    with pytest.raises(RuntimeError):
        make(api, tree, dataset)
    assert leftovers(admin, tree.user.id) == (0, 0)


def test_a_failure_while_storing_leaves_no_report_and_no_file(api, admin, shop, monkeypatch):
    tree, dataset = shop
    real = Storage.upload_bytes
    seen = {"n": 0}

    def second_upload_fails(self, *args, **kwargs):
        seen["n"] += 1
        if seen["n"] == 2:
            raise StorageError("down")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Storage, "upload_bytes", second_upload_fails)
    response = make(api, tree, dataset)
    assert response.status_code == 503
    assert leftovers(admin, tree.user.id) == (0, 0)  # the first file was removed too


# --- history, access and deletion -------------------------------------------------------------


def test_history_lists_the_owners_reports_newest_first_with_filters(api, shop):
    tree, dataset = shop
    first = made(api, tree, dataset, title="Alpha")
    second = made(api, tree, dataset, title="Beta", language="uz")
    listing = api.get("/api/v1/reports", headers=tree.user.headers).json()
    assert [r["id"] for r in listing["items"]] == [second["id"], first["id"]]
    assert listing["total"] == 2 and "content" not in listing["items"][0]
    item = listing["items"][0]
    assert item["dataset_name"] and item["project_name"] and item["pdf_bytes"] > 0

    def ids(**params):
        found = api.get("/api/v1/reports", params=params, headers=tree.user.headers).json()
        return [r["id"] for r in found["items"]]

    assert ids(q="alpha") == [first["id"]]
    assert ids(dataset_id=dataset) == [second["id"], first["id"]]
    assert ids(project_id=tree.project["id"], sort="title", desc="false") == [
        first["id"], second["id"],
    ]  # fmt: skip
    assert ids(kind="runs") == []
    detail = api.get(f"/api/v1/reports/{first['id']}", headers=tree.user.headers).json()
    assert detail["content"]["title"] == "Alpha"


def test_another_user_can_neither_make_see_download_nor_delete_a_report(
    api, admin, make_user, shop
):
    tree, dataset = shop
    report = made(api, tree, dataset)
    bob = make_user()
    headers = bob.headers
    path = admin.run("select pdf_path from public.reports where id = :i", i=report["id"])[0][0]

    assert make(api, type("T", (), {"user": bob}), dataset).status_code == 404
    for method, url in (
        ("GET", f"/api/v1/reports/{report['id']}"),
        ("GET", f"/api/v1/reports/{report['id']}/file"),
        ("DELETE", f"/api/v1/reports/{report['id']}"),
        ("GET", f"/api/v1/datasets/{dataset}/report-columns"),
        ("GET", f"/api/v1/reports?dataset_id={dataset}"),
        ("GET", f"/api/v1/reports?project_id={tree.project['id']}"),
    ):
        assert api.request(method, url, headers=headers).status_code == 404, (method, url)
    assert api.get("/api/v1/reports", headers=headers).json()["items"] == []
    # Neither through Storage nor through the Data API with Bob's own token.
    stored = httpx2.get(
        f"{SUPABASE_URL}/storage/v1/object/authenticated/reports/{path}",
        headers=bob.data_api_headers, timeout=20,
    )  # fmt: skip
    assert stored.status_code in (400, 404)
    rows = httpx2.get(f"{SUPABASE_URL}/rest/v1/reports", headers=bob.data_api_headers, timeout=20)
    assert rows.json() == []
    # Alice still has it.
    assert fetch(api, tree, report["id"]).status_code == 200


def test_a_user_cannot_forge_or_edit_a_report_through_the_data_api(api, shop):
    tree, dataset = shop
    report = made(api, tree, dataset)
    headers = tree.user.data_api_headers | {"Prefer": "return=representation"}
    url = f"{SUPABASE_URL}/rest/v1/reports"
    forged = httpx2.post(
        url, headers=headers, timeout=20,
        json={"workspace_id": tree.workspace["id"], "dataset_id": dataset,
              "kind": "sales", "title": "fake", "language": "en", "status": "ready",
              "verification_status": "verified"},
    )  # fmt: skip
    assert forged.status_code in (401, 403)
    edited = httpx2.patch(
        f"{url}?id=eq.{report['id']}", headers=headers, timeout=20,
        json={"verification_status": "verified", "title": "x"},
    )  # fmt: skip
    assert edited.status_code in (401, 403)
    again = api.get(f"/api/v1/reports/{report['id']}", headers=tree.user.headers).json()
    assert again["title"] == report["title"]


def test_a_finished_report_cannot_be_changed_even_by_the_system_role(admin, api, shop):
    tree, dataset = shop
    report = made(api, tree, dataset)
    admin.run("begin")
    try:
        admin.run("set local role dataanalix_writer")
        admin.run(
            "select set_config('request.jwt.claims', :c, true)",
            c=json.dumps({"sub": tree.user.id, "role": "authenticated"}),
        )
        changed = admin.run(
            "update public.reports set verification_status = 'unverified' where id = :i"
            " returning id",
            i=report["id"],
        )
    except DatabaseError:
        changed = []
    finally:
        admin.run("rollback")
    assert changed == []


def test_deleting_a_report_removes_it_and_its_files(api, admin, shop):
    tree, dataset = shop
    report = made(api, tree, dataset)
    assert leftovers(admin, tree.user.id) == (1, 2)
    response = api.delete(f"/api/v1/reports/{report['id']}", headers=tree.user.headers)
    assert response.status_code == 204
    assert api.get(f"/api/v1/reports/{report['id']}", headers=tree.user.headers).status_code == 404
    assert leftovers(admin, tree.user.id) == (0, 0)  # cleaned after the response


def test_deleting_the_dataset_takes_its_reports_and_their_files_with_it(api, admin, shop):
    tree, dataset = shop
    made(api, tree, dataset)
    impact = api.get(f"/api/v1/datasets/{dataset}/impact", headers=tree.user.headers)
    assert impact.status_code == 200 and impact.json()["reports"] == 1
    assert api.delete(f"/api/v1/datasets/{dataset}", headers=tree.user.headers).status_code == 204
    assert api.get("/api/v1/reports", headers=tree.user.headers).json()["items"] == []
    assert leftovers(admin, tree.user.id) == (0, 0)  # rows gone, files removed after the response


def test_an_anonymous_caller_is_turned_away(api, shop):
    tree, dataset = shop
    report = made(api, tree, dataset)
    for method, url in (
        ("GET", "/api/v1/reports"),
        ("GET", f"/api/v1/reports/{report['id']}"),
        ("GET", f"/api/v1/reports/{report['id']}/file"),
        ("POST", f"/api/v1/datasets/{dataset}/reports"),
    ):
        assert api.request(method, url).status_code == 401


def test_the_detail_carries_worded_findings_and_section_statuses(api, shop):
    tree, dataset = shop
    report = made(api, tree, dataset, language="uz")
    detail = api.get(f"/api/v1/reports/{report['id']}", headers=tree.user.headers).json()
    outline = detail["outline"]
    assert outline["findings"] and all(f["status"] == "verified" for f in outline["findings"])
    assert any("Jami savdo" in f["text"] for f in outline["findings"])
    statuses = {s["id"]: s["status"] for s in outline["sections"]}
    assert statuses["overview"] == "verified" and statuses["quality"] == "verified"
    assert outline["limitations"] and "SECRET-NOTE" not in json.dumps(outline)
    assert not any("{" in text for text in outline["limitations"])  # every placeholder filled
    assert all(s["note"] is None or s["note"][0].isupper() for s in outline["sections"])


# --- a shop's Excel workbook ---------------------------------------------------------------------


def workbook() -> bytes:
    """A workbook as a shop would keep it: a notes sheet first, the sales on the second."""
    from datetime import date

    book = Workbook()
    notes = book.active
    notes.title = "Notes"
    notes.append(["remember", "to order"])
    notes.append(["flour", "yeast"])
    sales = book.create_sheet("Sales")
    sales.append(["Sana", "Mahsulot", "Filial", "Soni", "Summa"])
    rows = [
        (date(2026, 1, 5), "Non", "Toshkent", 2, 10000),
        (date(2026, 1, 20), "Sut", "Toshkent", 1, 8000),
        (date(2026, 2, 3), "Non", "Samarqand", 3, 15000),
        (date(2026, 2, 10), "Qand", "Samarqand", 4, 40000),
        (date(2026, 3, 11), "Non", "Buxoro", 5, 25000),
        (date(2026, 3, 12), "Sut", "Buxoro", 6, 48000),
    ]
    for row in rows:
        sales.append(list(row))
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@pytest.fixture
def book(api, make_tree):
    tree = make_tree()
    dataset = upload(api, tree, workbook(), "dokon.xlsx", XLSX_TYPE)["id"]
    preview(api, tree.user, dataset, sheet=1)
    return tree, dataset


def test_a_sales_report_is_made_from_the_chosen_sheet_of_an_excel_workbook(api, book):
    tree, dataset = book
    guess = api.get(
        f"/api/v1/datasets/{dataset}/report-columns", params={"sheet": 1}, headers=tree.user.headers
    ).json()
    assert guess["status"] == "ready"
    assert [c["name"] for c in guess["columns"]] == ["Sana", "Mahsulot", "Filial", "Soni", "Summa"]
    assert guess["detected"] == {
        "date": 0, "amount": 4, "product": 1, "category": None, "location": 2, "quantity": 3,
    }  # fmt: skip

    report = made(api, tree, dataset, sheet=1, language="uz", title="Dokon hisoboti")
    content = report["content"]
    assert content["dataset"]["format"] == "xlsx" and content["dataset"]["sheet"] == 1
    assert content["dataset"]["sheet_name"] == "Sales"
    assert content["columns_used"]["amount"] == "Summa"
    assert report["verification_status"] == "verified"
    states = {s["id"]: s["state"] for s in content["sections"]}
    assert states["overview"] == states["trend"] == states["products"] == "ok"
    overview = section(report, "overview")["view"]["columns"][0]
    assert (overview["sum"], overview["count"]) == (146000, 6)  # the sales sheet, not the notes
    top = section(report, "products")["view"]["top"][0]
    assert (top["label"], top["value"]) == ("Sut", 56000)
    assert "flour" not in json.dumps(report)  # nothing from the other sheet

    pdf = fetch(api, tree, report["id"], "pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    out = load_workbook(io.BytesIO(fetch(api, tree, report["id"], "xlsx").content))
    assert out.sheetnames[0] == "Qisqasi"


def test_the_notes_sheet_of_the_workbook_has_no_amount_to_report_on(api, book):
    tree, dataset = book
    response = make(api, tree, dataset, sheet=0)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "report_no_amount_column"


def columns_of(api, tree, dataset, **params):
    response = api.get(
        f"/api/v1/datasets/{dataset}/report-columns", params=params, headers=tree.user.headers
    )
    assert response.status_code == 200, response.text
    return response.json()


def total(report):
    return section(report, "overview")["view"]["columns"][0]["sum"]


def test_the_sheet_with_the_sales_is_found_when_none_is_named(api, book):
    tree, dataset = book
    guess = columns_of(api, tree, dataset)
    assert guess["sheet"] == 1  # not the first sheet, which has notes
    assert guess["sheets"] == [{"index": 0, "name": "Notes"}, {"index": 1, "name": "Sales"}]
    [told] = [note for note in guess["notes"] if note["code"] == "sheet"]
    assert told["sure"] and told["names"] == ["Notes"]
    report = made(api, tree, dataset)
    assert report["content"]["dataset"]["sheet_name"] == "Sales" and total(report) == 146000
    assert report["verification_status"] == "verified"  # no other sheet has sales


def test_a_sheet_for_each_month_makes_one_report(api, make_tree):
    book = Workbook()
    book.remove(book.active)
    for month, name in enumerate(("Yanvar", "Fevral", "Mart"), start=1):
        sheet = book.create_sheet(name)
        sheet.append(["Sana", "Mahsulot", "Summa"])
        for day in range(1, 11):
            sheet.append([f"{day:02d}.{month:02d}.2026", "Non" if day % 2 else "Sut", 1000 * month])
    buffer = io.BytesIO()
    book.save(buffer)
    tree = make_tree()
    dataset = upload(api, tree, buffer.getvalue(), "oylar.xlsx", XLSX_TYPE)["id"]
    preview(api, tree.user, dataset)

    guess = columns_of(api, tree, dataset)
    assert [sheet["name"] for sheet in guess["sheets"]] == [
        "Yanvar", "Fevral", "Mart", "Yanvar + Fevral + Mart",
    ]  # fmt: skip
    assert guess["sheet"] == 3
    whole = made(api, tree, dataset)
    assert total(whole) == 60000 and whole["verification_status"] == "verified"
    [told] = whole["content"]["reading"]
    assert told["code"] == "joined" and told["names"] == ["Yanvar", "Fevral", "Mart"]
    points = section(whole, "trend")["view"]["points"]
    assert len(points) > 3  # of three months, not of one
    daily = section(whole, "daily")
    assert (daily["view"]["average"], daily["view"]["days"]) == (2000, 30)
    assert daily["verification"]["status"] == "verified" and daily["run_id"]
    detail = api.get(f"/api/v1/reports/{whole['id']}", headers=tree.user.headers).json()
    assert "A day brings 2,000 on average. Days that have sales: 30." in [
        found["text"] for found in detail["outline"]["findings"]
    ]
    # One month can still be chosen, and the report says what it leaves out.
    one = made(api, tree, dataset, sheet=1)
    assert total(one) == 20000
    [told] = [note for note in one["content"]["reading"] if note["code"] == "sheet"]
    assert told["names"] == ["Yanvar", "Mart"]


# Thousands with a dot in some rows only, and no column for the money of a sale.
LOOSE = (
    "Kassa daftari\n\nSana;Mahsulot;Narx;Soni\n"
    "05.01.2026;Un;310000;2\n06.01.2026;Choy;12.500;4\n"
    "07.01.2026;Un;310000;1\n08.01.2026;Shakar;13.500;10\n"
).encode("cp1251")


def test_a_table_with_its_days_side_by_side_becomes_a_desk_and_a_report(api, make_tree):
    tree, workbook = make_tree(), Workbook()
    prices = {"Non": 4000, "Sut": 12000, "Choy": 30000}
    days = [f"{day:02d}.10.2026" for day in range(1, 15)]
    pieces = {name: [(n * 3 + at) % 5 for n in range(14)] for at, name in enumerate(prices)}
    listed = workbook.active
    listed.title = "Narxlar"
    for row in (["Mahsulot", "Narx"], *map(list, prices.items())):
        listed.append(row)
    sold = workbook.create_sheet("Savdo")
    sold.append(["Mahsulot", "Narx", *days])
    for name, price in prices.items():
        sold.append([name, price, *[n or None for n in pieces[name]]])
    total = sum(prices[name] * sum(counts) for name, counts in pieces.items())
    content = io.BytesIO()
    workbook.save(content)
    dataset = upload(api, tree, content.getvalue(), "hisob.xlsx", XLSX_TYPE)["id"]

    # The file is not changed: one more sheet has a row for each good's day.
    shown = preview(api, tree.user, dataset)
    assert shown["sheets"] == ["Narxlar", "Savdo", "Savdo (kunma-kun)"] and shown["best"] == 2
    long = preview(api, tree.user, dataset, sheet=2)
    assert long["total_rows"] == sum(1 for counts in pieces.values() for n in counts if n)

    found = desk(api, tree.user, dataset).json()
    cards = {card["id"]: card["value"] for card in found["cards"]}
    assert (found["sheet"], cards["sales"]) == (2, total)
    assert not {"rows", "average"} & set(cards)  # such a row is not a sale to be counted

    report = made(api, tree, dataset, language="uz")
    assert report["content"]["dataset"]["sheet_name"] == "Savdo (kunma-kun)"
    assert section(report, "overview")["view"]["columns"][0]["sum"] == total
    codes = [finding["code"] for finding in report["content"]["findings"]]
    assert "sum" in codes and "total" not in codes


def test_what_was_read_by_guess_keeps_a_report_from_verified_until_confirmed(api, make_tree):
    tree = make_tree()
    dataset = upload(api, tree, LOOSE, "kassa.csv")["id"]
    page = preview(api, tree.user, dataset)
    assert [column["name"] for column in page["columns"]] == [
        "Sana", "Mahsulot", "Narx", "Soni", "Narx × Soni",
    ]  # fmt: skip
    assert page["made"] == page["amount"] == 4 and page["rows"][0]["values"][-1] == "620000"
    assert [note["code"] for note in page["notes"] if not note["sure"]] == ["number", "multiplied"]
    # The dataset is described by what is in the file.
    recorded = api.get(f"/api/v1/datasets/{dataset}", headers=tree.user.headers).json()
    assert recorded["column_names"] == ["Sana", "Mahsulot", "Narx", "Soni"]
    assert recorded["column_count"] == 4

    guessed = made(api, tree, dataset)
    assert total(guessed) == 1115000 and guessed["verification_status"] == "partially_verified"
    assert guessed["content"]["dataset"]["columns"] == 4  # what the file holds
    checks = {
        s["id"]: (s["verification"]["status"], s["verification"].get("reason"))
        for s in guessed["content"]["sections"]
        if "verification" in s
    }
    assert checks["overview"] == checks["daily"] == ("partially_verified", "reading")
    detail = api.get(f"/api/v1/reports/{guessed['id']}", headers=tree.user.headers).json()
    assert any("12.500" in line["text"] for line in detail["outline"]["reading"])

    confirmed = made(api, tree, dataset, confirmed=True)
    assert total(confirmed) == 1115000 and confirmed["verification_status"] == "verified"
    # The check of the arithmetic was reused, and its record was not touched by the guess.
    assert confirmed["content"]["calculation"]["reused"] > 0


# --- why the sales changed --------------------------------------------------------------------


def two_weeks() -> bytes:
    """In the second week bread is dearer and sells less."""
    rows = ["sold_on,product,city,customer,qty,revenue"]
    for n in range(14):
        count, price = (6, 5000) if n >= 7 else (10, 4000)
        rows.append(f"2026-11-{n + 2:02d},Bread,Samarkand,Ali Valiev,{count},{count * price}")
    return ("\n".join(rows) + "\n").encode()


@pytest.mark.parametrize(
    ("language", "sheet", "title"),
    [
        ("en", "Why it changed", "Why did sales fall lately?"),
        ("uz", "Nega o'zgardi", "Oxirgi kunlarda savdo nega kamaydi?"),
        ("ru", "Почему изменилось", "Почему продажи упали в последнее время?"),
    ],
)
def test_a_report_says_why_the_sales_changed(api, make_tree, language, sheet, title):
    tree = make_tree()
    dataset = upload(api, tree, two_weeks(), name="weeks.csv")["id"]
    note = {"first": "2026-11-10", "last": "2026-11-12", "text": "=Repairs"}
    notes = f"/api/v1/datasets/{dataset}/day-notes"
    assert api.put(notes, json={"notes": [note]}, headers=tree.user.headers).status_code == 200

    report = made(api, tree, dataset, language=language)
    why = report["content"]["why"]
    assert (why["value"], why["before"]) == (210000, 280000)
    assert why["late"] == {"first": "2026-11-09", "last": "2026-11-15"}
    assert "Ali Valiev" not in json.dumps(report["content"])  # a report names no people

    detail = api.get(f"/api/v1/reports/{report['id']}", headers=tree.user.headers).json()
    shown = detail["outline"]["why"]
    assert shown["title"] == title and shown["down"] and shown["change"].startswith("−70")
    assert [item["title"] for item in shown["beside"]] == ["=Repairs"]
    assert "Bread (−70" in shown["summary"]

    book = load_workbook(io.BytesIO(fetch(api, tree, report["id"], "xlsx").content))
    assert book.sheetnames[1] == sheet
    cells = [cell for row in book[sheet].iter_rows() for cell in row]
    assert title in [cell.value for cell in cells]
    assert {cell.data_type for cell in cells if cell.value == "=Repairs"} == {"s"}
    assert fetch(api, tree, report["id"], "pdf").content.startswith(b"%PDF-")


def test_a_report_without_a_time_before_says_nothing_of_it(api, make_tree):
    tree = make_tree()
    dataset = upload(api, tree, two_weeks(), name="weeks.csv")["id"]
    report = made(api, tree, dataset, first="2026-11-02", last="2026-11-08")
    assert report["content"]["why"] is None
    assert "why_left_out" not in report["content"]["limitations"]


def months(*days: tuple[str, str]) -> bytes:
    """A shop that sells bread every day of the given stretches, less in each next one."""
    rows = ["sold_on,product,qty,revenue"]
    for at, (first, last) in enumerate(days):
        day, end = date.fromisoformat(first), date.fromisoformat(last)
        while day <= end:
            rows.append(f"{day},Bread,{9 - at},{(9 - at) * 4000}")
            day += timedelta(days=1)
    return ("\n".join(rows) + "\n").encode()


def test_a_whole_files_report_compares_its_last_whole_month(api, make_tree):
    tree = make_tree()
    data = months(
        ("2026-09-02", "2026-09-30"), ("2026-10-01", "2026-10-31"), ("2026-11-01", "2026-11-12")
    )
    dataset = upload(api, tree, data, name="months.csv")["id"]
    report = made(api, tree, dataset)
    why = report["content"]["why"]
    # November has only begun, and a day off does not make September a part of a month.
    assert why["late"] == {"first": "2026-10-01", "last": "2026-10-31"}
    assert why["early"] == {"first": "2026-09-01", "last": "2026-09-30"}
    assert (why["value"], why["before"]) == (31 * 32000, 29 * 36000)
    detail = api.get(f"/api/v1/reports/{report['id']}", headers=tree.user.headers).json()
    assert detail["outline"]["why"]["title"] == "Why did sales fall in the last full month?"

    # A month that was picked is set beside the month before it, not beside as many days.
    picked = made(api, tree, dataset, first="2026-10-01", last="2026-10-31")
    assert picked["content"]["why"]["early"] == why["early"]
    assert "over" not in picked["content"]["why"]
