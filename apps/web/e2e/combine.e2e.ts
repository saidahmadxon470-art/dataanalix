/** Files made into one, and why a week sold less, through the site as a person uses it. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { accessToken, createUser, deleteUsers, loadKeys, logIn, upload } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const owner = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), project: "" };
const other = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), project: "" };

const made: Record<string, string> = {};
const days = (from: number, price: number) =>
  "Sana,Mahsulot,Soni,Summa\n" +
  Array.from({ length: 7 }, (_, n) => `2026-11-${String(from + n).padStart(2, "0")},Non,2,${2 * price}`).join("\n") +
  "\n";

async function prepare(user: typeof owner) {
  await createUser(user.address);
  const access_token = await accessToken(user.address);
  const post = async (path: string, name: string) => {
    const response = await fetch(`${API}${path}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${access_token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    return (await response.json()).id as string;
  };
  const workspace = await post("/workspaces", "Sales");
  user.project = await post(`/workspaces/${workspace}/projects`, "Autumn");
  await logIn(user.browser, user.address);
}

async function ask(browser: Browser, path: string, body: object, method = "POST", headers = {}) {
  for (let left = 100; left > 0; left--) {
    const result = await browser.request(path, {
      method,
      body: JSON.stringify(body),
      headers: { "content-type": "application/json", ...headers },
    });
    const answer = JSON.parse(result.html);
    const ready = answer.status === undefined || answer.status === "failed" || (answer.status === "ready" && answer.complete !== false);
    if (ready || result.status >= 300) return { status: result.status, answer };
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`${path} never became ready`);
}

beforeAll(async () => {
  loadKeys();
  await prepare(owner);
  await prepare(other);
  for (const [name, content] of [
    ["First", days(1, 5000)],
    ["Second", days(8, 4000)],
    ["Costs", "Mahsulot,Tannarx\nNon,3000\n"],
  ])
    made[name] = JSON.parse((await upload(owner.browser, owner.project, `${name}.csv`, content)).html).id;
});
afterAll(async () => {
  const page = await owner.browser.get("/datasets");
  for (const [, id] of page.html.matchAll(/href="\/datasets\/([0-9a-f-]{36})"/g)) {
    await owner.browser.submit(`/datasets/${id}`, "Delete for good");
  }
  await deleteUsers([owner.address, other.address]);
});

describe("several files made into one", () => {
  it("is offered on the list and on the page of a file", async () => {
    expect((await owner.browser.get("/datasets")).html).toContain('href="/datasets/combine"');
    const page = await owner.browser.get(`/datasets/combine?file=${made.First}`);
    expect(page.status).toBe(200);
    for (const name of ["First", "Second", "Costs"]) expect(page.html).toContain(name);
    expect((await other.browser.get("/datasets/combine")).html).toContain("at least two files");
  });

  it("puts weeks under one another and names the files it was made from", async () => {
    const datasets = [made.First, made.Second];
    const seen = await ask(owner.browser, "/api/combinations/preview", { datasets });
    expect(seen.answer.summary).toMatchObject({ mode: "stack", rows: 14, alike: true });
    const saved = await ask(owner.browser, "/api/combinations", { datasets, mode: "stack", name: "Both weeks" });
    expect(saved.status).toBe(201);
    made.Both = saved.answer.dataset.id;
    const page = (await owner.browser.get(`/datasets/${made.Both}?tab=about`)).html;
    for (const id of datasets) expect(page).toContain(`/datasets/${id}`);
  });

  it("is refused to guests, to other people and to other sites", async () => {
    const body = { datasets: [made.First, made.Second] };
    const path = "/api/combinations/preview";
    expect((await ask(new Browser(), path, body)).status).toBe(401);
    expect((await ask(other.browser, path, body)).status).toBe(404);
    const forged = await ask(owner.browser, path, body, "POST", { "sec-fetch-site": "cross-site" });
    expect(forged.status).toBe(403);
  });
});

describe("why a week sold less", () => {
  it("is the price here, and a note of the owner stands beside it", async () => {
    const note = { first: "2026-11-09", last: "2026-11-10", text: "Repairs" };
    const path = `/api/datasets/${made.Both}/day-notes`;
    expect((await ask(owner.browser, path, { notes: [note] }, "PUT")).answer).toEqual({ notes: [note] });
    expect((await ask(other.browser, path, { notes: [] }, "PUT")).status).toBe(404);

    const { answer } = await ask(owner.browser, `/api/datasets/${made.Both}/dashboard`, { days: 7, why: true });
    expect(answer.why).toMatchObject({ value: 56000, before: 70000 });
    const kinds = Object.fromEntries(answer.why.kinds.map((k: { code: string; effect: number }) => [k.code, k.effect]));
    expect(kinds.price).toBe(-14000);
    expect(answer.why.events).toContainEqual(expect.objectContaining({ code: "note", text: "Repairs" }));
  });
});
