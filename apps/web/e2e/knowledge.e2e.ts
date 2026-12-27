/** The knowledge base as people see it: only administrators get the screens, and the workflow works. */
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { createUser, deleteUsers, loadKeys, logIn } from "./support";

const root = fileURLToPath(new URL("../../../", import.meta.url));
const python = `${root}services/api/.venv/Scripts/python.exe`;
const helper = fileURLToPath(new URL("./knowledge_admin.py", import.meta.url));
const slug = `e2e-${randomUUID().slice(0, 8)}`;
const writer = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), id: "" };
const reviewer = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), id: "" };
const plain = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), id: "" };
let entry = "";

const helperRun = (action: string, id: string) =>
  execFileSync(python, ["-I", helper, action, id], { encoding: "utf8" });

beforeAll(async () => {
  loadKeys();
  for (const user of [writer, reviewer, plain]) {
    user.id = await createUser(user.address);
    await logIn(user.browser, user.address);
  }
  helperRun("add", writer.id);
  helperRun("add", reviewer.id);
});

afterAll(async () => {
  for (const user of [writer, reviewer]) helperRun("remove", user.id);
  await deleteUsers([writer.address, reviewer.address, plain.address]);
});

describe("who can open the knowledge base", () => {
  it("shows administrators the menu item and the page", async () => {
    const dashboard = await writer.browser.get("/dashboard");
    expect(dashboard.html).toContain('href="/knowledge"');
    const page = await writer.browser.get("/knowledge");
    expect(page.status).toBe(200);
    expect(page.html).toContain("Knowledge base");
  });

  it("gives everyone else neither the menu item nor the pages", async () => {
    const dashboard = await plain.browser.get("/dashboard");
    expect(dashboard.html).not.toContain('href="/knowledge"');
    for (const path of ["/knowledge", "/knowledge/new", "/knowledge/sources"]) {
      const page = await plain.browser.get(path);
      expect(page.html).toContain("NEXT_HTTP_ERROR_FALLBACK;404");
    }
    expect((await new Browser().get("/knowledge")).location).toContain("/login");
  });
});

describe("writing and reviewing", () => {
  it("adds a source and a draft entry that nobody can use yet", async () => {
    const source = await writer.browser.submit("/knowledge/sources", 'name="license"', {
      name: "E2E handbook",
      kind: "internal",
      language: "en",
      license: "Own text",
    });
    expect(source.status).toBeLessThan(400);
    const sources = await writer.browser.get("/knowledge/sources");
    expect(sources.html).toContain("E2E handbook");
    const options = await writer.browser.get("/knowledge/new");
    const sourceId = new RegExp(`<option value="([0-9a-f-]{36})"[^>]*>E2E handbook`).exec(options.html)![1];

    const created = await writer.browser.submit("/knowledge/new", 'name="slug"', {
      slug,
      language: "en",
      category: "statistics",
      difficulty: "beginner",
      topic: "Averages",
      tags: "median, mean",
      title: `E2E median advice ${slug}`,
      summary: "Use the median for skewed columns.",
      body: "When a column is skewed, the median describes a typical row better than the mean.",
      source_id: sourceId,
      source_ref: "",
      change_note: "",
    });
    expect(created.status).toBeLessThan(400);
    const list = await writer.browser.get(`/knowledge?q=${slug}`);
    entry = /href="\/knowledge\/([0-9a-f-]{36})"/.exec(list.html)![1];
    expect(list.html).toContain(">Draft<"); // not the catalogue text sent to the browser
  });

  it("keeps a second administrator's approval as the only way to go live", async () => {
    let page = await writer.browser.get(`/knowledge/${entry}`);
    expect(page.html).toContain(">No version is checked yet");
    await writer.browser.submit(`/knowledge/${entry}`, 'name="versionId"', { step: "submit" });
    page = await writer.browser.get(`/knowledge/${entry}`);
    expect(page.html).toContain(">Waiting for a check<");
    expect(page.html).toContain(">You wrote this version, so someone else must check it.<");

    // The author's own approval is refused.
    await writer.browser.submit(`/knowledge/${entry}`, 'name="versionId"', { step: "approve" });
    page = await writer.browser.get(`/knowledge/${entry}`);
    expect(page.html).toContain(">No version is checked yet");

    await reviewer.browser.submit(`/knowledge/${entry}`, 'name="versionId"', {
      step: "approve",
      note: "checked",
    });
    page = await reviewer.browser.get(`/knowledge/${entry}`);
    expect(page.html).toContain(">Checked<");
    expect(page.html).not.toContain(">No version is checked yet");
  });

  it("filters the list and archives an entry for good", async () => {
    const approved = await writer.browser.get(`/knowledge?q=${slug}&status=approved`);
    expect(approved.html).toContain(`E2E median advice ${slug}`);
    const drafts = await writer.browser.get(`/knowledge?q=${slug}&status=draft`);
    expect(drafts.html).not.toContain(`E2E median advice ${slug}`);

    await writer.browser.submit(`/knowledge/${entry}`, "Put in the archive", {});
    const archived = await writer.browser.get(`/knowledge?q=${slug}&status=archived`);
    expect(archived.html).toContain(`E2E median advice ${slug}`);
    const page = await writer.browser.get(`/knowledge/${entry}`);
    expect(page.html).toContain(">This article is in the archive.<");
  });

  it("shows the same screens in Uzbek", async () => {
    const uzbek = new Browser();
    await logIn(uzbek, writer.address);
    await uzbek.submit("/dashboard", 'aria-label="Language"', { locale: "uz" });
    const page = await uzbek.get("/knowledge");
    expect(page.html).toContain("Bilimlar bazasi");
  });
});
