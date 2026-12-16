/** Evaluation results as people see them: administrators only, stored from the command line. */
import { execFileSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, loadKeys, logIn } from "./support";

const api = fileURLToPath(new URL("../../../services/api/", import.meta.url));
const python = `${api}.venv/Scripts/python.exe`;
const helper = fileURLToPath(new URL("./knowledge_admin.py", import.meta.url));
const password = randomUUID();
const label = `e2e-${randomUUID().slice(0, 8)}`;
const owner = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), id: "" };
const plain = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), id: "" };
let run = "";

beforeAll(async () => {
  loadKeys();
  for (const user of [owner, plain]) {
    const created = await admin("/users", {
      method: "POST",
      body: JSON.stringify({ email: user.address, password, email_confirm: true }),
    });
    user.id = (await created.json()).id;
    await logIn(user.browser, user.address, password);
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
    expect(page.html).toContain(">Plan validity<");
    expect(page.html).toContain("A scripted model gave the expected plans");
    expect(page.html).toContain("planner-001");
    const failed = await owner.browser.get(`/evaluation/${run}`);
    expect(failed.html).toContain("No case matches these filters.");
    const compared = await owner.browser.get(`/evaluation/compare?base=${run}&other=${run}`);
    expect(compared.html).toContain("Got worse: 0");
  });

  it("exports the run as a file", async () => {
    const file = await owner.browser.get(`/api/evaluation/${run}/export`);
    expect(file.status).toBe(200);
    expect(JSON.parse(file.html).results).toHaveLength(14);
  });

  it("speaks Uzbek", async () => {
    await owner.browser.submit("/dashboard", 'aria-label="Language"', { locale: "uz" });
    expect((await owner.browser.get(`/evaluation/${run}`)).html).toContain(">Reja to&#x27;g&#x27;riligi<");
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
