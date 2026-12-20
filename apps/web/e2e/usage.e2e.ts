/** Usage and limits through the web app: the page, the numbers and who sees whose. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, grant, loadKeys, logIn } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const password = randomUUID();
const one = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), token: "" };
const two = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser(), token: "" };

async function prepare(user: typeof one) {
  await admin("/users", {
    method: "POST",
    body: JSON.stringify({ email: user.address, password, email_confirm: true }),
  });
  const { access_token } = await (await grant("password", { email: user.address, password })).json();
  user.token = access_token;
  await logIn(user.browser, user.address, password);
}

const post = async (user: typeof one, path: string, body: object) =>
  (
    await fetch(`${API}${path}`, {
      method: "POST",
      headers: { Authorization: `Bearer ${user.token}`, "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
  ).json();

beforeAll(async () => {
  loadKeys();
  await prepare(one);
  await prepare(two);
  const workspace = await post(one, "/workspaces", { name: "Usage" });
  await post(one, `/workspaces/${workspace.id}/projects`, { name: "Counted" });
});
afterAll(async () => {
  await deleteUsers([one.address, two.address]);
});

describe("usage page", () => {
  it("shows the plan, the limits and what is used, in English", async () => {
    const page = await one.browser.get("/usage");
    expect(page.status).toBe(200);
    expect(page.html).toContain("Usage and limits");
    expect(page.html).toContain("Plan: Free beta");
    expect(page.html).toContain("AI requests");
    expect(page.html).toContain("0 of 30");
    expect(page.html).toContain("1 of 20"); // the one project this account made
    expect(page.html).toContain("up to 25 MB");
    expect(page.html).toContain("UTC");
    expect(page.html).not.toContain("You have reached a limit");
  });

  it("is in the navigation and in Uzbek on request", async () => {
    const page = await one.browser.get("/dashboard");
    expect(page.html).toContain('href="/usage"');
    const uzbek = new Browser("en-US");
    await logIn(uzbek, one.address, password);
    await uzbek.submit("/usage", 'aria-label="Language"', { locale: "uz" });
    const uz = await uzbek.get("/usage");
    expect(uz.html).toContain("Foydalanish va limitlar");
    expect(uz.html).toContain("Bepul beta");
    expect(uz.html).toContain("30 dan 0");
  });

  it("keeps each account's numbers to itself", async () => {
    const mine = await one.browser.get("/usage");
    const theirs = await two.browser.get("/usage");
    // Choosing Uzbek above is saved on the account, so this page may be in either language.
    expect(mine.html).toMatch(/1 of 20|20 dan 1</);
    expect(theirs.html).toMatch(/0 of 20|20 dan 0</);
    expect(theirs.html).not.toContain("Counted");
  });

  it("sends signed-out visitors to the login page", async () => {
    const response = await new Browser().get("/usage");
    expect(response.status).toBe(307);
    expect(response.location).toContain("/login");
  });
});
