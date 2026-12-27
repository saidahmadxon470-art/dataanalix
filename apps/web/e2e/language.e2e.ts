import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { createUser, deleteUsers, loadKeys, logIn, sql } from "./support";

const address = `e2e-${randomUUID()}@example.test`;

beforeAll(async () => {
  loadKeys();
  await createUser(address);
});
afterAll(() => deleteUsers([address]));

const lang = (html: string) => /<html lang="([^"]+)"/.exec(html)?.[1];
const heading = (html: string) => /<h1[^>]*>([^<]*)</.exec(html)?.[1]?.replace(/&#x27;/g, "'");

/** Presses a button of the language selector, as a browser without JavaScript would. */
const choose = (browser: Browser, url: string, locale: string, selector = "Language") =>
  browser.submit(url, `aria-label="${selector}"`, { locale });

describe("guests", () => {
  it.each([
    [undefined, "en", "Log in"],
    ["uz-UZ,uz;q=0.9,en;q=0.5", "uz", "Kirish"],
    ["ru-RU,ru;q=0.9", "ru", "Вход"],
    ["fr-FR,fr;q=0.9", "en", "Log in"],
  ])("with Accept-Language %s get %s", async (header, locale, title) => {
    const page = await new Browser(header).get("/login");
    expect([lang(page.html), heading(page.html)]).toEqual([locale, title]);
  });

  it("keep their choice across pages and reloads, whatever the browser says", async () => {
    const browser = new Browser("en-US,en;q=0.9");
    await choose(browser, "/login", "uz");
    for (const [path, title] of [
      ["/login", "Kirish"],
      ["/login", "Kirish"],
      ["/", "Savdo faylini yuklang va do'koningiz ahvolini ko'ring"],
    ]) {
      const page = await browser.get(path);
      expect([path, lang(page.html), heading(page.html)]).toEqual([path, "uz", title]);
    }
    await choose(browser, "/login", "ru", "Til");
    expect(heading((await browser.get("/login")).html)).toBe("Вход");
    await choose(browser, "/login", "en", "Язык");
    expect(heading((await browser.get("/login")).html)).toBe("Log in");
  });

  it("ignore a language that is not supported", async () => {
    const browser = new Browser();
    browser.cookies.set("dataanalix-locale", "fr");
    expect(lang((await browser.get("/login")).html)).toBe("en");
  });

  it.each([
    ["uz", "Kirish bekor qilindi.", "Sahifa topilmadi"],
    ["ru", "Вход отменён.", "Страница не найдена"],
  ])("see what went wrong, and missing pages, in %s", async (locale, cancelled, notFound) => {
    const browser = new Browser(locale);
    const { location } = await browser.get("/auth/callback?error=access_denied");
    expect((await browser.get(location!)).html).toContain(cancelled);
    const missing = await browser.get("/no-such-page");
    expect(missing.status).toBe(404);
    expect(heading(missing.html) ?? missing.html).toContain(notFound);
  });
});

describe("signed-in users", () => {
  const phone = new Browser("en-US");
  const laptop = new Browser("en-US");

  it("start in the language they chose on the login page", async () => {
    sql(`update auth.users set created_at = now() where email = '${address}'`); // the first time
    await choose(phone, "/login", "uz");
    await logIn(phone, address);
    expect(lang((await phone.get("/dashboard")).html)).toBe("uz");
  });

  it("get their profile language on another device", async () => {
    sql(`update auth.users set created_at = now() - interval '1 day' where email = '${address}'`);
    await choose(laptop, "/login", "en"); // this device was last used in English
    await logIn(laptop, address);
    expect(lang((await laptop.get("/dashboard")).html)).toBe("uz");
  });

  it("save a switch to the profile, so every device follows", async () => {
    await choose(laptop, "/dashboard", "en", "Til");
    for (const device of [laptop, phone]) {
      const page = await device.get("/projects");
      expect([lang(page.html), heading(page.html)]).toEqual(["en", "Folders"]);
    }
    const settings = await phone.get("/settings");
    expect(settings.html).toMatch(/<option value="en" selected/);
  });

  it("keep the language after logging out", async () => {
    await choose(phone, "/dashboard", "uz");
    await phone.submit("/dashboard", "Chiqish");
    expect(lang((await phone.get("/login")).html)).toBe("uz");
  });

  it("show content people typed as it is, in every language", async () => {
    await laptop.submit("/projects", 'name="projectName"', { projectName: "Savdo hisoboti" });
    await choose(laptop, "/dashboard", "en", "Til");
    expect((await laptop.get("/projects")).html).toContain("Savdo hisoboti");
  });
});
