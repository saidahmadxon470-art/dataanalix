/** Uploading through the web app, as the browser does: session cookie, raw file body. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, grant, loadKeys, logIn } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const password = randomUUID();
const owner = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), project: "" };
const other = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), project: "" };

async function prepare(user: typeof owner) {
  await admin("/users", {
    method: "POST",
    body: JSON.stringify({ email: user.address, password, email_confirm: true }),
  });
  const { access_token } = await (await grant("password", { email: user.address, password })).json();
  const post = async (path: string, name: string) => {
    const response = await fetch(`${API}${path}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${access_token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ name }),
    });
    return (await response.json()).id as string;
  };
  const workspace = await post("/workspaces", "Sales");
  user.project = await post(`/workspaces/${workspace}/projects`, "Q4");
  await logIn(user.browser, user.address, password);
}

beforeAll(async () => {
  loadKeys();
  await prepare(owner);
  await prepare(other);
});
afterAll(async () => {
  // Deleting the datasets first removes their files; deleting the account alone would not.
  for (const user of [owner, other]) {
    const page = await user.browser.get("/datasets");
    for (const [, id] of page.html.matchAll(/href="\/datasets\/([0-9a-f-]{36})"/g)) {
      await remove(user.browser, id);
    }
  }
  await deleteUsers([owner.address, other.address]);
});

const upload = (
  browser: Browser,
  project: string,
  name: string,
  body: string,
  headers: Record<string, string> = {},
) =>
  browser.request(`/api/uploads/${project}`, {
    method: "POST",
    body,
    headers: { "content-type": "text/csv", "x-file-name": encodeURIComponent(name), ...headers },
  });

const remove = (browser: Browser, id: string) =>
  browser.submit(`/datasets/${id}`, 'name="datasetId"');

// More than the 10 MB that the proxy would cut a body down to.
const LARGE = "region,sales\n" + "Tashkent,120\n".repeat(950_000);
let dataset = "";

describe("uploading through the web app", () => {
  it("sends a large file through whole and lists it", async () => {
    const result = await upload(owner.browser, owner.project, "Savdo 2026.csv", LARGE);
    expect(result.status, result.html).toBe(201);
    const body = JSON.parse(result.html);
    expect(body.size_bytes).toBe(LARGE.length);
    expect(LARGE.length).toBeGreaterThan(12_000_000);
    dataset = body.id;

    for (const path of ["/datasets", `/projects/${owner.project}`, `/datasets/${dataset}`]) {
      expect((await owner.browser.get(path)).html, path).toContain("Savdo 2026");
    }
  });

  it("gives the owner the original back", async () => {
    const result = await owner.browser.get(`/api/datasets/${dataset}/file`);
    expect(result.status).toBe(200);
    expect(result.html === LARGE).toBe(true);
  });

  it("shows the API's reason when a file is refused", async () => {
    const result = await upload(owner.browser, owner.project, "bad.csv", 'a,b\n"open,1\n');
    expect([result.status, JSON.parse(result.html).error.code]).toEqual([422, "malformed_csv"]);
  });

  it("refuses guests and other sites", async () => {
    const guest = await upload(new Browser(), owner.project, "a.csv", "a\n1\n");
    expect(guest.status).toBe(401);
    const forged = await upload(owner.browser, owner.project, "a.csv", "a\n1\n", {
      "sec-fetch-site": "cross-site",
    });
    expect(forged.status).toBe(403);
  });

  it("keeps other users out", async () => {
    const intruder = other.browser;
    expect((await upload(intruder, owner.project, "a.csv", "a\n1\n")).status).toBe(404);
    expect((await intruder.get(`/datasets/${dataset}`)).html).not.toContain("Savdo 2026");
    const file = await intruder.get(`/api/datasets/${dataset}/file`);
    expect(file.location).toBe(`/datasets/${dataset}?download=failed`);
    expect((await intruder.get("/datasets")).html).not.toContain("Savdo 2026");
  });

  it("deletes the dataset and its file after confirmation", async () => {
    const result = await remove(owner.browser, dataset);
    expect(result.location).toBe("/datasets");
    expect((await owner.browser.get("/datasets")).html).not.toContain("Savdo 2026");
    const gone = await owner.browser.get(`/api/datasets/${dataset}/file`);
    expect(gone.location).toBe(`/datasets/${dataset}?download=failed`);
  });
});
