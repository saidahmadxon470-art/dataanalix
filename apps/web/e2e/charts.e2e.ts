/** Charts through the web app: the proxy routes, the pages and who may reach them. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, grant, loadKeys, logIn } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const password = randomUUID();
const owner = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), dataset: "" };
const other = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), dataset: "" };
const config = { type: "bar", x: 0, y: { fn: "sum", column: 1 } };

async function prepare(user: typeof owner, rows?: string) {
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
  await logIn(user.browser, user.address, password);
  if (!rows) return;
  const workspace = await post("/workspaces", "Sales");
  const project = await post(`/workspaces/${workspace}/projects`, "Q4");
  const uploaded = await user.browser.request(`/api/uploads/${project}`, {
    method: "POST",
    body: rows,
    headers: { "content-type": "text/csv", "x-file-name": "shop.csv" },
  });
  user.dataset = JSON.parse(uploaded.html).id;
}

const send = (browser: Browser, url: string, method: string, body: object) =>
  browser.request(url, {
    method,
    body: JSON.stringify(body),
    headers: { "content-type": "application/json" },
  });

/** Asks again while the file is being read. */
async function values(browser: Browser, dataset: string) {
  for (let attempt = 0; attempt < 100; attempt++) {
    const response = await send(browser, `/api/datasets/${dataset}/charts/data`, "POST", {
      config,
    });
    const body = JSON.parse(response.html);
    if (body.status !== "preparing") return { status: response.status, body };
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error("still preparing");
}

beforeAll(async () => {
  loadKeys();
  await prepare(owner, "city,sales\nTashkent,100\nSamarkand,300\nTashkent,200\n");
  await prepare(other);
});
afterAll(async () => {
  // Deleting the dataset first removes its file; deleting the account alone would not.
  const page = await owner.browser.get(`/datasets/${owner.dataset}`);
  const form = /name="datasetId" value="([0-9a-f-]{36})"/.exec(page.html);
  if (form) {
    await owner.browser.submit(`/datasets/${owner.dataset}`, "Delete permanently", {});
  }
  await deleteUsers([owner.address, other.address]);
});

describe("charts", () => {
  let chart = "";

  it("calculates, saves and reopens a chart for its owner", async () => {
    const drawn = await values(owner.browser, owner.dataset);
    expect(drawn.status).toBe(200);
    expect(drawn.body.data.categories).toEqual(["Samarkand", "Tashkent"]);
    expect(drawn.body.data.series[0].values).toEqual([300, 300]);

    const saved = await send(owner.browser, `/api/datasets/${owner.dataset}/charts`, "POST", {
      name: "Sales by city",
      config,
    });
    expect(saved.status).toBe(201);
    chart = JSON.parse(saved.html).id;

    expect((await owner.browser.get("/charts")).html).toContain("Sales by city");
    expect((await owner.browser.get(`/charts/${chart}`)).html).toContain("Sales by city");
    const renamed = await send(owner.browser, `/api/charts/${chart}`, "PATCH", { name: "Shops" });
    expect(renamed.status).toBe(200);
    expect((await owner.browser.get("/charts")).html).toContain("Shops");
  });

  it("shows another user nothing of it", async () => {
    const drawn = await values(other.browser, owner.dataset);
    expect(drawn.status).toBe(404);
    expect((await other.browser.get("/charts")).html).not.toContain("Shops");
    // These pages stream behind a loading state, so "not found" is in the body, not the status.
    for (const url of [`/charts/${chart}`, `/datasets/${owner.dataset}/charts/new`]) {
      const { html } = await other.browser.get(url);
      expect(html).toContain("NEXT_HTTP_ERROR_FALLBACK;404");
      expect(html).not.toContain("Shops");
      expect(html).not.toContain("shop.csv");
    }
    const taken = await send(other.browser, `/api/charts/${chart}`, "PATCH", { name: "mine" });
    expect(taken.status).toBe(404);
  });

  it("refuses other sites and signed-out visitors", async () => {
    const url = `/api/datasets/${owner.dataset}/charts/data`;
    const forged = await owner.browser.request(url, {
      method: "POST",
      body: JSON.stringify({ config }),
      headers: { "content-type": "application/json", "sec-fetch-site": "cross-site" },
    });
    expect(forged.status).toBe(403);
    const anonymous = new Browser();
    expect((await send(anonymous, url, "POST", { config })).status).toBe(401);
    expect((await anonymous.get(`/charts/${chart}`)).location).toContain("/login");
  });

  it("refuses a chart that would mislead, with its reason", async () => {
    const response = await send(owner.browser, `/api/datasets/${owner.dataset}/charts`, "POST", {
      name: "Line",
      config: { type: "line", x: 0 },
    });
    expect(response.status).toBe(422);
    expect(JSON.parse(response.html).error.code).toBe("chart_needs_order");
  });
});
