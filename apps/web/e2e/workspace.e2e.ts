/** The screens of folders, files, the log and charts, the home page, and who may see them. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser, seen } from "./browser";
import { accessToken, createUser, deleteUsers, loadKeys, logIn, upload } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const owner = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), token: "" };
const other = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), token: "" };
const ids = { project: "", dataset: "", chart: "" };
const config = { type: "bar", x: 0, y: { fn: "sum", column: 1 } };

async function signUp(user: typeof owner) {
  await createUser(user.address);
  user.token = await accessToken(user.address);
  await logIn(user.browser, user.address);
}

const post = async (user: typeof owner, path: string, body: object) => {
  const response = await fetch(`${API}${path}`, {
    method: "POST",
    headers: { Authorization: `Bearer ${user.token}`, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return (await response.json()).id as string;
};

beforeAll(async () => {
  loadKeys();
  await signUp(owner);
  await signUp(other);
  const workspace = await post(owner, "/workspaces", { name: "Sales" });
  ids.project = await post(owner, `/workspaces/${workspace}/projects`, { name: "Quarterly sales" });
  const csv = "city,sales\nTashkent,100\nSamarkand,300\nTashkent,200\n";
  const uploaded = await upload(owner.browser, ids.project, "shop.csv", csv);
  ids.dataset = JSON.parse(uploaded.html).id;
  for (let attempt = 0; attempt < 100 && !ids.chart; attempt++) {
    const saved = await owner.browser.request(`/api/datasets/${ids.dataset}/charts`, {
      method: "POST",
      body: JSON.stringify({ name: "Sales by city", config }),
      headers: { "content-type": "application/json" },
    });
    if (saved.status === 201) ids.chart = JSON.parse(saved.html).id;
    else await new Promise((resolve) => setTimeout(resolve, 100));
  }
});

afterAll(async () => {
  // Deleting the project first removes its files; deleting the account alone would not.
  await fetch(`${API}/projects/${ids.project}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${owner.token}` },
  });
  await deleteUsers([owner.address, other.address]);
});

describe("workspace screens", () => {
  it("lists the owner's folder, and finds it by search", async () => {
    const all = await owner.browser.get("/projects");
    expect(all.html).toContain("Quarterly sales");
    const found = await owner.browser.get("/projects?q=quarterly");
    expect(found.html).toContain("Quarterly sales");
    const none = await owner.browser.get("/projects?q=zzz-nothing");
    expect(none.html).not.toContain("Quarterly sales");
    expect(none.html).toContain("Nothing found");
  });

  it("shows a folder with its file, its charts and what can be done with it", async () => {
    const html = seen((await owner.browser.get(`/projects/${ids.project}`)).html);
    expect(html).toContain("Quarterly sales");
    expect(html).toContain(`href="/datasets/${ids.dataset}"`);
    expect(html).toContain(`href="/charts?project_id=${ids.project}"`);
    expect(html).toContain("Change the folder");
    expect(html).toContain("Delete this folder?");
    // What goes with it is counted, and nothing is said about what there is none of.
    expect(html).toMatch(/With it go: 1 file, 1 chart(, \d+ calculations?)?\./);
  });

  it("filters datasets, charts and history without breaking on odd values", async () => {
    expect((await owner.browser.get("/datasets?kind=original&q=shop")).html).toContain("shop");
    expect((await owner.browser.get("/datasets?kind=cleaned")).html).toContain("Nothing found");
    expect((await owner.browser.get("/charts?type=bar")).html).toContain("Sales by city");
    expect((await owner.browser.get("/charts?type=pie")).html).toContain("Nothing found");
    for (const url of [
      "/projects?sort=%27%3Bdrop&offset=-5&q=%25",
      "/datasets?kind=x&status=y&sort=z&offset=abc",
      "/history?outcome=bogus&since=notadate&project_id=nope&operation=x",
      "/charts?type=x&dataset_id=nope",
    ]) {
      const page = await owner.browser.get(url);
      expect(page.status, url).toBe(200);
      expect(page.html, url).not.toContain("Application error");
    }
  });

  it("draws the newest file on the home page, and says what goes with a file", async () => {
    const home = seen((await owner.browser.get("/dashboard")).html);
    expect(home).toContain("600"); // 100 + 300 + 200
    expect(home).toContain("Tashkent");
    const file = seen((await owner.browser.get(`/datasets/${ids.dataset}`)).html);
    expect(file).toMatch(/With it go: 1 chart(, \d+ calculations?)?\./);
  });
});

describe("another user", () => {
  it("sees nothing of it in lists or on the dashboard", async () => {
    for (const url of ["/projects", "/datasets", "/charts", "/history", "/dashboard"]) {
      const { html } = await other.browser.get(url);
      expect(html, url).not.toContain("Quarterly sales");
      expect(html, url).not.toContain("Sales by city");
      expect(html, url).not.toContain("shop.csv");
    }
  });

  it("cannot open it by address, even with a filter that names it", async () => {
    for (const url of [
      `/projects/${ids.project}`,
      `/datasets/${ids.dataset}`,
      `/charts/${ids.chart}`,
    ]) {
      const { html } = await other.browser.get(url);
      // These pages stream behind a loading state, so "not found" is in the body.
      expect(html, url).toContain("NEXT_HTTP_ERROR_FALLBACK;404");
      expect(html, url).not.toContain("Quarterly sales");
    }
    for (const url of [`/charts?project_id=${ids.project}`, `/history?project_id=${ids.project}`]) {
      const { html } = await other.browser.get(url);
      expect(html, url).not.toContain("Sales by city");
    }
  });

  it("cannot rename or delete it through the API", async () => {
    const headers = { Authorization: `Bearer ${other.token}`, "Content-Type": "application/json" };
    const url = `${API}/projects/${ids.project}`;
    expect((await fetch(url, { method: "PATCH", headers, body: '{"name":"mine"}' })).status).toBe(404);
    expect((await fetch(url, { method: "DELETE", headers })).status).toBe(404);
    expect((await owner.browser.get(`/projects/${ids.project}`)).html).toContain("Quarterly sales");
  });

  it("cannot reach any of it signed out", async () => {
    const anonymous = new Browser();
    for (const url of ["/projects", "/history", `/history/${randomUUID()}`, "/charts"]) {
      expect((await anonymous.get(url)).location, url).toContain("/login");
    }
  });
});
