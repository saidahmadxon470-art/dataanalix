/** The AI connection card in settings: honest about an unconfigured server. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, loadKeys, logIn } from "./support";

const password = randomUUID();
const address = `e2e-${randomUUID()}@example.test`;
const browser = new Browser();

beforeAll(async () => {
  loadKeys();
  await admin("/users", {
    method: "POST",
    body: JSON.stringify({ email: address, password, email_confirm: true }),
  });
  await logIn(browser, address, password);
});
afterAll(() => deleteUsers([address]));

describe("settings: AI connection", () => {
  it("says AI is not configured when no provider is set, and offers no test", async () => {
    const { html } = await browser.get("/settings");
    expect(html).toContain("AI connection");
    expect(html).toContain("Not configured");
    expect(html).not.toMatch(/<button[^>]*>Test connection/);
  });

  it("is for signed-in users only", async () => {
    expect((await new Browser().get("/settings")).location).toContain("/login");
  });
});
