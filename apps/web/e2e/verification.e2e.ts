/** Result verification as the user sees it: the run's page, and checking it again. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, grant, loadKeys, logIn } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const password = randomUUID();
const owner = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser() };
const other = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser() };
let token = "";
let dataset = "";
let run = "";

const call = async (path: string, init: RequestInit = {}) =>
  fetch(`${API}${path}`, {
    ...init,
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
  });

beforeAll(async () => {
  loadKeys();
  for (const user of [owner, other]) {
    await admin("/users", {
      method: "POST",
      body: JSON.stringify({ email: user.address, password, email_confirm: true }),
    });
  }
  token = (await (await grant("password", { email: owner.address, password })).json()).access_token;
  const post = async (path: string, name: string) =>
    ((await (await call(path, { method: "POST", body: JSON.stringify({ name }) })).json()).id as string);
  const workspace = await post("/workspaces", "Sales");
  const project = await post(`/workspaces/${workspace}/projects`, "Q4");
  await logIn(owner.browser, owner.address, password);
  await logIn(other.browser, other.address, password);
  const csv = "city,sales\nBuxoro,10\nBuxoro,20\nNamangan,5\nNamangan,\n";
  const uploaded = await owner.browser.request(`/api/uploads/${project}`, {
    method: "POST",
    body: csv,
    headers: { "content-type": "text/csv", "x-file-name": encodeURIComponent("Verify.csv") },
  });
  dataset = JSON.parse(uploaded.html).id;
  for (let attempt = 0; attempt < 100; attempt++) {
    const response = await call(`/datasets/${dataset}/analysis`, {
      method: "POST",
      body: JSON.stringify({
        operation: "aggregate",
        group_by: [{ column: 0 }],
        measures: [{ fn: "sum", column: 1 }],
      }),
    });
    const body = await response.json();
    if (body.status !== "preparing") {
      run = body.run_id;
      break;
    }
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
});

afterAll(async () => {
  const page = await owner.browser.get("/datasets");
  for (const [, id] of page.html.matchAll(/href="\/datasets\/([0-9a-f-]{36})"/g)) {
    await owner.browser.submit(`/datasets/${id}`, "Delete permanently");
  }
  await deleteUsers([owner.address, other.address]);
});

describe("verification on a run's page", () => {
  it("has nothing verified before anyone has checked it", async () => {
    expect(run).toMatch(/^[0-9a-f-]{36}$/);
    const { html } = await owner.browser.get(`/history/${run}`);
    expect(html).toContain("Verification details");
    expect(html).toContain("This result has not been checked independently.");
    expect(html).not.toContain("Verified</span>");
  });

  it("checks the run again from the file and shows how, with every check", async () => {
    const done = await owner.browser.submit(`/history/${run}`, "Verify again");
    expect(done.status).toBeLessThan(400);
    const { html } = await owner.browser.get(`/history/${run}`);
    expect(html).toContain("Verified");
    expect(html).toContain("How it was checked");
    expect(html).toContain("Traceability");
    expect(html).toContain("Second calculation");
    expect(html).toContain("Totals and groups");
    expect(html).not.toContain("Verification failed");
  });

  it("keeps earlier checks when it is verified again", async () => {
    await owner.browser.submit(`/history/${run}`, "Verify again");
    const { html } = await owner.browser.get(`/history/${run}`);
    expect(html).toContain("Earlier checks");
  });

  it("is not shown to, or checkable by, anyone else", async () => {
    const page = await other.browser.get(`/history/${run}`);
    expect(page.html).toContain("NEXT_HTTP_ERROR_FALLBACK;404");
    expect(page.html).not.toContain("Verify.csv");
    expect((await new Browser().get(`/history/${run}`)).location).toContain("/login");
  });
});
