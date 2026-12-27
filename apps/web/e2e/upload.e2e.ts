/** Uploading as the browser does: the site says where a file goes, and checks it afterwards. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser, seen } from "./browser";
import {
  accessToken,
  createUser,
  deleteUsers,
  loadKeys,
  logIn,
  SUPABASE,
  upload,
} from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const owner = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), project: "" };
const other = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), project: "" };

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
  user.project = await post(`/workspaces/${workspace}/projects`, "Q4");
  await logIn(user.browser, user.address);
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

const remove = (browser: Browser, id: string) =>
  browser.submit(`/datasets/${id}`, "Delete for good");

const LARGE = "region,sales\n" + "Tashkent,120\n".repeat(950_000);
let dataset = "";

describe("uploading through the web app", () => {
  it("sends a large file through whole and lists it", async () => {
    const result = await upload(owner.browser, owner.project, "Savdo 2026.csv", LARGE);
    expect(result.status, result.html).toBe(200);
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
      headers: { "sec-fetch-site": "cross-site" },
    });
    expect(forged.status).toBe(403);
  });

  it("gives up an upload that is not finished, and never a dataset", async () => {
    const giveUp = (browser: Browser, id: string) =>
      browser.request(`/api/datasets/${id}/upload`, { method: "DELETE" });
    const started = await owner.browser.request(`/api/uploads/${owner.project}`, {
      method: "POST",
      body: JSON.stringify({ filename: "Given up.csv", size_bytes: 8, content_type: "text/csv" }),
    });
    const { dataset_id, url } = JSON.parse(started.html);

    expect((await giveUp(new Browser(), dataset_id)).status).toBe(401);
    expect((await giveUp(other.browser, dataset_id)).status).toBe(404);
    expect((await giveUp(owner.browser, dataset_id)).status).toBe(200);
    const late = await fetch(url, {
      method: "PUT",
      body: "a,b\n1,2\n",
      headers: { "content-type": "text/csv" },
    });
    expect(late.ok).toBe(false);
    expect((await giveUp(owner.browser, dataset)).status).toBe(404);
    const { html } = await owner.browser.get("/datasets");
    expect([html.includes("Savdo 2026"), html.includes("Given up")]).toEqual([true, false]);
  });

  it("lets a page send files to Supabase and nowhere else", async () => {
    const response = await fetch("http://localhost:3000/login", { redirect: "manual" });
    const policy = response.headers.get("content-security-policy") ?? "";
    const allowed = /connect-src ([^;]*)/.exec(policy)?.[1].split(" ") ?? [];
    expect(allowed.filter((source) => !source.startsWith("ws"))).toEqual(["'self'", SUPABASE]);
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

describe("previewing through the web app", () => {
  let id = "";
  const preview = async (browser: Browser, query = "") => {
    for (let attempt = 0; attempt < 100; attempt++) {
      const result = await browser.get(`/api/datasets/${id}/preview?${query}`);
      const body = JSON.parse(result.html);
      if (body.status !== "preparing") return { status: result.status, body };
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    throw new Error("still preparing");
  };

  beforeAll(async () => {
    const csv = "city,sales\n" + Array.from({ length: 120 }, (_, i) => `City ${i},${i}\n`).join("");
    const result = await upload(owner.browser, owner.project, "Preview.csv", csv);
    id = JSON.parse(result.html).id;
  });

  it("pages, searches and sorts for the owner", async () => {
    const first = await preview(owner.browser);
    expect(first.body.status).toBe("ready");
    expect([first.body.total_rows, first.body.rows.length]).toEqual([120, 50]);
    expect((await preview(owner.browser, "page=3")).body.rows[0].values[0]).toBe("City 100");
    expect((await preview(owner.browser, "sort=1&order=desc")).body.rows[0].values[1]).toBe("119");
    expect((await preview(owner.browser, "search=city%2011")).body.matched_rows).toBe(11);
    expect((await owner.browser.get(`/datasets/${id}`)).status).toBe(200);
  });

  it("refuses bad parameters, guests and other users", async () => {
    expect((await preview(owner.browser, "limit=100000")).status).toBe(422);
    const guest = await new Browser().get(`/api/datasets/${id}/preview`);
    expect(guest.status).toBe(401);
    const intruder = await preview(other.browser).catch(() => null);
    expect(intruder?.status).toBe(404);
  });
});

describe("profiling through the web app", () => {
  let id = "";
  const profile = async (browser: Browser) => {
    for (let attempt = 0; attempt < 100; attempt++) {
      const result = await browser.get(`/api/datasets/${id}/profile`);
      const body = JSON.parse(result.html);
      if (body.status !== "preparing") return { status: result.status, body };
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    throw new Error("still preparing");
  };

  beforeAll(async () => {
    const csv = "city,sales\nBuxoro,10\nBuxoro,10\nNamangan,\n";
    const result = await upload(owner.browser, owner.project, "Profile.csv", csv);
    id = JSON.parse(result.html).id;
  });

  it("profiles the file for its owner only", async () => {
    const { body } = await profile(owner.browser);
    expect(body.status).toBe("ready");
    expect([body.sheets[0].rows, body.sheets[0].duplicate_rows]).toEqual([3, 1]);
    expect(body.sheets[0].columns[1].missing).toBe(1);
    expect((await new Browser().get(`/api/datasets/${id}/profile`)).status).toBe(401);
    expect((await profile(other.browser)).status).toBe(404);
  });
});

describe("cleaning through the web app", () => {
  let id = "";
  const csv = "city,sales\n Buxoro ,10\n Buxoro ,10\nNamangan,\n";
  const steps = [{ op: "trim", columns: [] }, { op: "drop_duplicates" }];
  const send = (browser: Browser, path: string, body: object, headers = {}) =>
    browser.request(`/api/datasets/${id}/cleaning${path}`, {
      method: "POST",
      body: JSON.stringify(body),
      headers: { "content-type": "application/json", ...headers },
    });
  const preview = async (browser: Browser) => {
    for (let attempt = 0; attempt < 100; attempt++) {
      const result = await send(browser, "/preview", { sheet: 0, steps });
      const body = JSON.parse(result.html);
      if (body.status !== "preparing") return { status: result.status, body };
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    throw new Error("still preparing");
  };

  beforeAll(async () => {
    const result = await upload(owner.browser, owner.project, "Clean.csv", csv);
    id = JSON.parse(result.html).id;
  });

  it("previews, saves a linked copy and keeps the original", async () => {
    expect((await owner.browser.get(`/datasets/${id}/clean`)).status).toBe(200);
    const { body } = await preview(owner.browser);
    expect([body.summary.rows_before, body.summary.rows_after]).toEqual([3, 2]);

    const saved = await send(owner.browser, "", {
      sheet: 0,
      steps,
      token: body.token,
      name: "Clean (cleaned)",
    });
    expect(saved.status, saved.html).toBe(201);
    const version = JSON.parse(saved.html).dataset;
    expect(version.parent_id).toBe(id);

    expect((await owner.browser.get(`/api/datasets/${id}/file`)).html).toBe(csv);
    const copy = await owner.browser.get(`/api/datasets/${version.id}/file`);
    expect(copy.html.replace(/^﻿/, "")).toBe("city,sales\nBuxoro,10\nNamangan,\n");

    const about = async (id: string) =>
      seen((await owner.browser.get(`/datasets/${id}?tab=about`)).html);
    const original = await about(id);
    expect(original).toContain("Cleaned copies");
    expect(original).toContain("Clean (cleaned)");
    expect(await about(version.id)).toContain("Cleaned from:");
    expect(seen((await owner.browser.get("/history")).html)).toContain("Data cleaning");
  });

  it("refuses guests, other sites and other users", async () => {
    const body = { sheet: 0, steps };
    expect((await send(new Browser(), "/preview", body)).status).toBe(401);
    const forged = await send(owner.browser, "/preview", body, { "sec-fetch-site": "cross-site" });
    expect(forged.status).toBe(403);
    expect((await send(other.browser, "/preview", body)).status).toBe(404);
    expect((await other.browser.get(`/datasets/${id}/clean`)).html).not.toContain("Clean.csv");
  });
});
