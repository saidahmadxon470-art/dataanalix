/** Every main page, in all languages and themes, for a new user and a guest. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { createUser, deleteUsers, loadKeys, logIn } from "./support";

const address = `e2e-${randomUUID()}@example.test`;
const PAGES = [
  "/dashboard", "/projects", "/datasets", "/charts", "/analyst", "/reports", "/history",
  "/usage", "/settings", "/help", "/feedback",
]; // fmt: skip
const user = new Browser("en-US");

/** The text a person would read: no scripts, styles or data for the framework. */
const visible = (html: string) =>
  html
    .replace(/<(script|style|template)[\s\S]*?<\/\1>/g, " ")
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ");

const FAULTS = /MISSING_MESSAGE|\bundefined\b|\[object |\bNaN\b|\{[a-zA-Z]+\}|\b(?:settings|errors|messages|login|usage)\.[a-z]+[A-Z]\w*/;

beforeAll(async () => {
  loadKeys();
  await createUser(address);
  await logIn(user, address);
});
afterAll(async () => {
  await deleteUsers([address]);
});

async function setLook(locale: "en" | "uz" | "ru", theme: "light" | "dark" | "system") {
  await user.submit("/settings", 'name="theme"', { locale, theme });
}

// The look is chosen on the settings page, which needs the API.
describe.skipIf(process.env.API_DOWN === "1").each([
  ["en", "light"],
  ["uz", "dark"],
  ["ru", "system"],
] as const)("pages in %s with the %s theme", (locale, theme) => {
  beforeAll(() => setLook(locale, theme));

  it.each(PAGES)("%s shows a finished page (no raw keys, no placeholders)", async (path) => {
    const page = await user.get(path);
    expect([path, page.status]).toEqual([path, 200]);
    expect(page.html).toContain(`<html lang="${locale}" data-theme="${theme}"`);
    const text = visible(page.html);
    expect(text.match(FAULTS)?.[0] ?? null).toBeNull();
    expect(text.length).toBeGreaterThan(80); // not an empty shell
  });

  it("a new user is told what to do, not shown an empty table", async () => {
    for (const path of ["/datasets", "/charts", "/reports", "/history"]) {
      const text = visible((await user.get(path)).html);
      expect(text).not.toMatch(/\b0 of 0\b/);
    }
  });
});

describe("expired and broken sessions", () => {
  const cookieName = () => [...user.cookies.keys()].find((k) => k.startsWith("dataanalix-auth"))!;

  it("a garbage session cookie is a sign-in redirect, not an error", async () => {
    const broken = new Browser();
    broken.cookies.set("dataanalix-auth", "garbage");
    for (const path of ["/dashboard", "/settings", "/datasets"]) {
      const result = await broken.get(path);
      expect([path, result.status]).toEqual([path, 307]);
      expect(result.location).toContain("/login");
    }
  });

  it("a cut-off or altered token is refused the same way", async () => {
    const real = user.cookies.get(cookieName())!;
    for (const value of [real.slice(0, real.length - 40), real.slice(0, 60) + "xx" + real.slice(62)]) {
      const altered = new Browser();
      altered.cookies.set(cookieName(), value);
      const result = await altered.get("/dashboard");
      expect(result.status).toBe(307);
      expect(result.html).not.toMatch(/Traceback|at [\w.$<>]+ \(/);
    }
  });

  it("the signed-out site is reachable and says how to sign in", async () => {
    const guest = new Browser("uz");
    const home = await guest.get("/");
    expect(home.status).toBe(200);
    expect(home.html).toContain('href="/login"');
    expect(visible((await guest.get("/login")).html).match(FAULTS)?.[0] ?? null).toBeNull();
  });
});

describe.skipIf(process.env.API_DOWN === "1")("the dashboard", () => {
  it("promises nothing that is not built, and leads to usage", async () => {
    await setLook("en", "system");
    const page = await user.get("/dashboard");
    const text = visible(page.html);
    expect(text).not.toMatch(/Coming soon|Not tracked yet/);
    expect(page.html).toContain('href="/usage"');
  });
});

describe("when the API is not reachable", () => {
  // Run by hand with the API stopped: `API_DOWN=1 npm run test:e2e -- ui` (a test must not stop
  // a server that other tests are using).
  it.runIf(process.env.API_DOWN === "1")("pages say so and stay up", async () => {
    for (const path of PAGES) {
      const page = await user.get(path);
      expect([path, page.status < 500]).toEqual([path, true]);
      expect(visible(page.html)).not.toMatch(/Traceback|ECONNREFUSED|fetch failed/);
    }
    expect((await user.get("/api/health")).status).toBeLessThan(600);
    // Codes from the Telegram bot go through the API; without it the login page says so.
    const guest = new Browser("en-US");
    const code = await guest.get((await guest.get("/auth/telegram?next=/datasets")).location!);
    expect(code.location).toBe("/login?problem=unavailable&next=%2Fdatasets");
  });
});
