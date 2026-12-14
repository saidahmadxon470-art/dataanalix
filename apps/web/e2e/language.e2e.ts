import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { deleteUsers, email, loadKeys, logIn, MAIL } from "./support";

const address = `e2e-${randomUUID()}@example.test`;
const password = randomUUID();

beforeAll(loadKeys);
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
    ["ru-RU,ru;q=0.9", "en", "Log in"],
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
      ["/signup", "Hisob yaratish"],
      ["/forgot-password", "Parolni tiklash"],
      ["/verify-email", "Emailingizni tekshiring"],
      ["/", "Ma'lumotni qarorga aylantiring."],
    ]) {
      const page = await browser.get(path);
      expect([path, lang(page.html), heading(page.html)]).toEqual([path, "uz", title]);
    }
    await choose(browser, "/login", "en", "Til");
    expect(heading((await browser.get("/signup")).html)).toBe("Create account");
  });

  it("ignore a language that is not supported", async () => {
    const browser = new Browser();
    browser.cookies.set("dataanalix-locale", "fr");
    expect(lang((await browser.get("/login")).html)).toBe("en");
  });

  it("see server-side errors and missing pages in their language", async () => {
    const browser = new Browser("uz");
    const failed = await logIn(browser, `nobody-${randomUUID()}@example.test`, password);
    expect(failed.html).toContain("Email yoki parol noto&#x27;g&#x27;ri.");
    const missing = await browser.get("/no-such-page");
    expect(missing.status).toBe(404);
    expect(heading(missing.html) ?? missing.html).toContain("Sahifa topilmadi");
  });
});

describe("signed-in users", () => {
  const phone = new Browser("en-US");
  const laptop = new Browser("en-US");

  it("sign up in their language and get the email in it", async () => {
    await choose(phone, "/signup", "uz");
    await phone.submit("/signup", 'name="confirmPassword"', {
      fullName: "Aziza Karimova",
      email: address,
      password,
      confirmPassword: password,
    });
    const message = await email(address, "email");
    expect(message.subject).toBe("DATAANALIX: emailingizni tasdiqlang");
    expect(message.html).toContain("Emailni tasdiqlash");

    await phone.submit(message.link, 'name="token_hash"');
    expect(lang((await phone.get("/dashboard")).html)).toBe("uz");
  });

  it("get their profile language on another device", async () => {
    await choose(laptop, "/login", "en"); // this device was last used in English
    await logIn(laptop, address, password);
    expect(lang((await laptop.get("/dashboard")).html)).toBe("uz");
  });

  it("save a switch to the profile, so every device follows", async () => {
    await choose(laptop, "/dashboard", "en", "Til");
    for (const device of [laptop, phone]) {
      const page = await device.get("/projects");
      expect([lang(page.html), heading(page.html)]).toEqual(["en", "Projects"]);
    }
    const settings = await phone.get("/settings");
    expect(settings.html).toMatch(/<option value="en" selected/);
  });

  it("get later emails in the newly chosen language", async () => {
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await fetch(`${MAIL}/messages`, { method: "DELETE" });
    await new Browser().submit("/forgot-password", 'name="email"', { email: address });
    const message = await email(address, "recovery");
    expect(message.subject).toBe("DATAANALIX: reset your password");
    expect(message.html).toContain("Choose a new password");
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
