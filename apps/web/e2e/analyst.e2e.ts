/** The AI analyst screens when no AI provider is configured on the server. */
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

describe("analyst", () => {
  it("is for signed-in users only", async () => {
    expect((await new Browser().get("/analyst")).location).toContain("/login");
  });

  it("asks for a dataset first and offers no question box without one", async () => {
    const html = seen((await browser.get("/analyst")).html);
    expect(html).toContain("The assistant is switched off on this site.");
    expect(html).toContain("Add a file first, then ask about it here.");
    expect(html).toContain("Your questions will be kept here.");
    expect(html).not.toContain('name="question"');
  });

  it("shows nothing for a conversation that does not exist or is not an id", async () => {
    for (const path of [`/analyst/${randomUUID()}`, "/analyst/not-an-id"]) {
      const { html } = await browser.get(path);
      expect(html, path).toContain("NEXT_HTTP_ERROR_FALLBACK;404");
      expect(html, path).not.toContain('name="question"');
    }
  });
});
