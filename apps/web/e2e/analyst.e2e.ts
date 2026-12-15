/** The AI analyst screens when no AI provider is configured on the server. */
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

describe("analyst", () => {
  it("is for signed-in users only", async () => {
    expect((await new Browser().get("/analyst")).location).toContain("/login");
  });

  it("asks for a dataset first and offers no question box without one", async () => {
    const { html } = await browser.get("/analyst");
    expect(html).toContain("AI Data Analyst");
    expect(html).toContain("Upload a dataset first");
    expect(html).toContain("No conversations yet");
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
