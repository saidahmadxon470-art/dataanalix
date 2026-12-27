/** The AI connection card in settings: honest about an unconfigured server. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser, seen } from "./browser";
import { createUser, deleteUsers, loadKeys, logIn } from "./support";

const address = `e2e-${randomUUID()}@example.test`;
const browser = new Browser();

beforeAll(async () => {
  loadKeys();
  await createUser(address);
  await logIn(browser, address);
});
afterAll(() => deleteUsers([address]));

describe("settings: AI connection", () => {
  it("says the assistant is off when no provider is set, and offers no test", async () => {
    const html = seen((await browser.get("/settings")).html);
    expect(html).toContain("AI assistant");
    expect(html).toContain("The AI assistant is off on this site.");
    expect(html).not.toContain("Check the connection");
  });

  it("is for signed-in users only", async () => {
    expect((await new Browser().get("/settings")).location).toContain("/login");
  });
});
