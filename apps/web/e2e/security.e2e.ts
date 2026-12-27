/** Phase 23: what the web app enforces whatever the page: headers, same-site rule, isolation. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { APP, Browser } from "./browser";
import { accessToken, createUser, deleteUsers, loadKeys, logIn, upload } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const one = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser("en-US"), token: "" };
const two = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser("en-US"), token: "" };
const SECRET = `Samarkand-${randomUUID()}`;
const MARKUP = `<img src=x onerror="alert(1)">`;
let projectId = "";
let datasetId = "";

async function prepare(user: typeof one) {
  await createUser(user.address);
  user.token = await accessToken(user.address);
  await logIn(user.browser, user.address);
}

const api = async (user: typeof one, path: string, body?: object) =>
  (
    await fetch(`${API}${path}`, {
      method: body ? "POST" : "GET",
      headers: { Authorization: `Bearer ${user.token}`, "Content-Type": "application/json" },
      body: body && JSON.stringify(body),
    })
  ).json();

beforeAll(async () => {
  loadKeys();
  await prepare(one);
  await prepare(two);
  const workspace = await api(one, "/workspaces", { name: MARKUP });
  const name = `Private ${MARKUP}`;
  const project = await api(one, `/workspaces/${workspace.id}/projects`, { name });
  projectId = project.id;
  const csv = `city,sales\n${SECRET},10\nBukhara,20\n"${MARKUP.replaceAll('"', '""')}",30\n`;
  const uploaded = await upload(one.browser, projectId, "private.csv", csv, {
    headers: { origin: APP },
  });
  datasetId = JSON.parse(uploaded.html).id;
});
afterAll(async () => {
  await deleteUsers([one.address, two.address]);
});

describe("headers", () => {
  it("every page carries the policy, with a nonce that changes per request", async () => {
    const [a, b] = await Promise.all(
      [1, 2].map(() => fetch(`${APP}/login`, { redirect: "manual" })),
    );
    const policy = a.headers.get("content-security-policy") ?? "";
    expect(policy).toContain("frame-ancestors 'none'");
    expect(policy).toContain("object-src 'none'");
    expect(policy).toMatch(/script-src 'self' 'nonce-[^']+' 'strict-dynamic'/);
    expect(policy).not.toMatch(/script-src[^;]*'unsafe-inline'/);
    expect(policy.match(/nonce-[^']+/)?.[0]).not.toBe(
      (b.headers.get("content-security-policy") ?? "").match(/nonce-[^']+/)?.[0],
    );
    expect(a.headers.get("x-frame-options")).toBe("DENY");
    expect(a.headers.get("x-content-type-options")).toBe("nosniff");
    expect(a.headers.get("permissions-policy")).toContain("camera=()");
    expect(a.headers.get("x-powered-by")).toBeNull();
  });

  it("scripts in the page carry the nonce the policy names", async () => {
    const response = await fetch(`${APP}/login`);
    const nonce = /nonce-([^']+)/.exec(response.headers.get("content-security-policy") ?? "")?.[1];
    const html = await response.text();
    const scripts = [...html.matchAll(/<script(?![^>]*type="application\/json")([^>]*)>[^<]+</g)];
    expect(scripts.length).toBeGreaterThan(0);
    for (const [, attributes] of scripts) expect(attributes).toContain(`nonce="${nonce}"`);
  });
});

describe("another site cannot act with a visitor's cookie", () => {
  const foreign: Record<string, string>[] = [
    { "sec-fetch-site": "cross-site", origin: "https://evil.example" },
    { "sec-fetch-site": "same-site", origin: "http://localhost:3001" },
    { origin: "http://localhost:3001" }, // an older browser: only Origin
  ];

  it("refuses to change or remove the picture", async () => {
    for (const headers of foreign) {
      for (const method of ["PUT", "DELETE"]) {
        const result = await one.browser.request("/api/avatar", { method, headers, body: method === "PUT" ? "x" : undefined });
        expect([method, result.status]).toEqual([method, 403]);
      }
    }
  });

  it("refuses an upload and a chart change the same way", async () => {
    for (const headers of foreign) {
      const sent = await upload(one.browser, projectId, "x.csv", "a\n1\n", { headers });
      expect(sent.status).toBe(403);
      for (const method of ["POST", "DELETE"]) {
        const path = `/api/datasets/${datasetId}/upload`;
        const result = await one.browser.request(path, { method, headers });
        expect([method, result.status]).toEqual([method, 403]);
      }
      const chart = await one.browser.request(`/api/charts/${randomUUID()}`, {
        method: "PATCH",
        headers,
        body: "{}",
      });
      expect(chart.status).toBe(403);
    }
  });

  it("refuses a form posted from another site", async () => {
    const page = await one.browser.get("/settings");
    const fields = Browser.hiddenFields(page.html, 'name="fullName"');
    const body = new FormData();
    for (const [name, value] of [...fields, ["fullName", "Hijacked"]]) body.append(name, value);
    const result = await one.browser.request("/settings", {
      method: "POST",
      body,
      headers: { origin: "https://evil.example" },
    });
    expect(result.status).toBeGreaterThanOrEqual(400);
    const profile = await api(one, "/me");
    expect(profile.full_name).not.toBe("Hijacked");
  });

  it("still accepts the site's own pages", async () => {
    const own = await one.browser.request("/api/avatar", {
      method: "DELETE",
      headers: { "sec-fetch-site": "same-origin" },
    });
    expect(own.status).toBeLessThan(500);
    expect(own.status).not.toBe(403);
  });
});

describe("signed-out and other users", () => {
  const paths = () => [
    "/dashboard", "/projects", "/datasets", "/charts", "/reports", "/history", "/usage",
    "/settings", "/analyst", `/projects/${projectId}`, `/datasets/${datasetId}`,
    `/api/datasets/${datasetId}/file`, `/api/datasets/${datasetId}/preview`,
    `/api/datasets/${datasetId}/profile`, "/api/avatar",
  ]; // fmt: skip

  it("sends a signed-out visitor to sign in, or answers 401, never data", async () => {
    const guest = new Browser();
    for (const path of paths()) {
      const result = await guest.get(path);
      expect([path, result.status === 307 || result.status === 401]).toEqual([path, true]);
      expect(result.html).not.toContain(SECRET);
    }
  });

  it("shows another user's project and files to nobody but the owner", async () => {
    for (const path of paths().slice(8, 14)) {
      const mine = await one.browser.get(path);
      const theirs = await two.browser.get(path);
      expect([path, mine.status]).toEqual([path, 200]);
      expect([path, theirs.status === 200 && theirs.html.includes(SECRET)]).toEqual([path, false]);
      expect(theirs.status === 200 ? theirs.html : "").not.toContain("Private");
    }
    // The file route sends anyone who may not have it back to the dataset page, with no body.
    const download = await two.browser.get(`/api/datasets/${datasetId}/file`);
    expect([download.status, download.location, download.html]).toEqual([
      307,
      `/datasets/${datasetId}?download=failed`,
      "",
    ]);
    const owned = await one.browser.get(`/api/datasets/${datasetId}/file`);
    expect([owned.status, owned.html.includes(SECRET)]).toEqual([200, true]);
  });
});

describe("text that comes from users", () => {
  it("is shown as text: a name that looks like markup does not become markup", async () => {
    const pages = ["/projects", `/projects/${projectId}`];
    for (const path of [...pages, `/datasets/${datasetId}`, "/dashboard", "/settings"]) {
      const { html } = await one.browser.get(path);
      expect([path, html.includes("<img src=x")]).toEqual([path, false]);
      if (pages.includes(path)) expect([path, html]).toEqual([path, expect.stringContaining("&lt;img src=x")]);
    }
  });
});

describe("errors", () => {
  it("an unknown page and a broken id are plain pages without internals", async () => {
    for (const path of ["/no-such-page", "/projects/not-an-id", `/datasets/${randomUUID()}`]) {
      const result = await one.browser.get(path);
      expect([path, [200, 404].includes(result.status)]).toEqual([path, true]);
      expect(result.html).not.toContain(SECRET);
      // The development server puts component stacks in <template> tags; a production build does not
      // (docs/security.md says to check a built server by hand: see "Manual checks").
      const shown = result.html.replace(/<template[^>]*>/g, "<template>");
      expect(shown).not.toMatch(/Traceback|ECONNREFUSED|postgres:\/\/|\bat [\w.$<>]+ \(/);
    }
  });
});
