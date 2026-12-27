/** Evaluation results as people see them: administrators only, stored from the command line. */
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser, seen } from "./browser";
import { createUser, deleteUsers, loadKeys, logIn } from "./support";

const api = fileURLToPath(new URL("../../../services/api/", import.meta.url));
const python = `${api}.venv/Scripts/python.exe`;
const helper = fileURLToPath(new URL("./knowledge_admin.py", import.meta.url));
const label = `e2e-${randomUUID().slice(0, 8)}`;
const owner = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), id: "" };
const plain = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), id: "" };
let run = "";

beforeAll(async () => {
  loadKeys();
  for (const user of [owner, plain]) {
    user.id = await createUser(user.address);
    await logIn(user.browser, user.address);
  }
  execFileSync(python, ["-I", helper, "add", owner.id]);
  const out = execFileSync(
    python,
    ["-m", "app.evaluation", "run", "--suite", "planner", "--label", label, "--store", "--user", owner.id],
    { cwd: api, encoding: "utf8" },
  );
  run = /stored run ([0-9a-f-]{36})/.exec(out)![1];
}, 60_000);

afterAll(async () => {
  execFileSync(python, ["-I", helper, "remove", owner.id]);
  await deleteUsers([owner.address, plain.address]);
});

describe("evaluation results", () => {
  it("shows an administrator the run, its metrics and its limits", async () => {
    const list = await owner.browser.get("/evaluation");
    expect(list.html).toContain(label);
    const page = await owner.browser.get(`/evaluation/${run}?status=all`);
    expect(page.status).toBe(200);
    expect(seen(page.html)).toContain("Chooses a possible calculation");
    expect(seen(page.html)).toContain("The answers here were prepared in advance.");
    expect(page.html).toContain("planner-001");
    const failed = await owner.browser.get(`/evaluation/${run}`);
    expect(seen(failed.html)).toContain("There are no such questions.");
    const compared = await owner.browser.get(`/evaluation/compare?base=${run}&other=${run}`);
    expect(seen(compared.html)).toContain("Got worse: 0");
  });

  it("exports the run as a file", async () => {
    const file = await owner.browser.get(`/api/evaluation/${run}/export`);
    expect(file.status).toBe(200);
    expect(JSON.parse(file.html).results).toHaveLength(14);
  });

  it("speaks Uzbek", async () => {
    await owner.browser.submit("/dashboard", 'aria-label="Language"', { locale: "uz" });
    const { html } = await owner.browser.get(`/evaluation/${run}`);
    expect(seen(html)).toContain("Bajarsa bo'ladigan hisobni tanlaydi");
  });

  it("gives everyone else nothing", async () => {
    expect((await plain.browser.get("/dashboard")).html).not.toContain('href="/evaluation"');
    for (const path of ["/evaluation", `/evaluation/${run}`]) {
      expect((await plain.browser.get(path)).html).toContain("NEXT_HTTP_ERROR_FALLBACK;404");
    }
    const file = await plain.browser.get(`/api/evaluation/${run}/export`);
    expect(file.html).not.toContain(label);
    expect((await new Browser().get("/evaluation")).location).toContain("/login");
  });
});
