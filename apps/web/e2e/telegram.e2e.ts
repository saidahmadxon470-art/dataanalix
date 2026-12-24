/**
 * Signing in with a code from the Telegram bot, all the way through the site, the API and
 * Supabase. Only Telegram itself is replaced, by services/api/tests/fake_telegram_server.py.
 */
import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { APP, Browser } from "./browser";
import {
  accountsOf, askForCode, deleteUsers, linkOn, loadKeys, needStandIn, newPerson, type Person, press, sql,
} from "./support"; // fmt: skip

const SERVICE = "/auth/telegram/protocol/openid-connect";
const alert = (html: string) => /role="alert"[^>]*>([^<]*)</.exec(html)?.[1];
const otherThan = (code: string) => (code === "123456" ? "654321" : "123456");

const people: Person[] = [];
function meet(...named: Parameters<typeof newPerson>) {
  people.push(newPerson(...named));
  return people.at(-1)!;
}

beforeAll(async () => {
  loadKeys();
  await needStandIn();
});
afterAll(() => deleteUsers(people.flatMap(accountsOf)));

describe("the page for the code", () => {
  it("leads to the bot by a button and a QR code, and keeps this browser's secret", async () => {
    const browser = new Browser("en-US");
    const { status, location } = await browser.get("/auth/telegram?next=/datasets");
    expect([status, location]).toEqual([307, "/login/telegram?next=%2Fdatasets"]);
    const page = await browser.get(location!);
    expect(page.status).toBe(200);
    expect(linkOn(page.html)).toMatch(/^https:\/\/t\.me\/standin_bot\?start=en-[\w-]{43}$/);
    expect(page.html).toContain('aria-label="QR code that opens @standin_bot in Telegram"');
    expect(page.html).toContain('autoComplete="one-time-code"');
    expect(page.html).toContain('href="/login?next=%2Fdatasets"');

    const cookie = browser.setCookieHeaders.find((h) => h.startsWith("dataanalix-telegram="))!;
    expect(cookie.toLowerCase()).toContain("httponly");
    expect(cookie.toLowerCase()).toContain("samesite=lax");
    expect(page.html).not.toContain(browser.cookies.get("dataanalix-telegram"));
  });

  it("speaks the language of the page, and so does the bot", async () => {
    const browser = new Browser("uz-UZ,uz;q=0.9");
    const page = await browser.get((await browser.get("/auth/telegram")).location!);
    expect(page.html).toContain("Bot yuborgan 6 xonali kodni yozing.");
    expect(linkOn(page.html)).toContain("start=uz-");
    expect(await press(linkOn(page.html), meet("Lola"))).toContain("Kirish kodingiz:");
  });

  it("opened without the button, says so instead of showing a link that cannot work", async () => {
    const browser = new Browser("en-US");
    const { location } = await browser.get("/login/telegram?next=/datasets");
    expect(location).toBe("/login?problem=failed&next=%2Fdatasets");
    expect(alert((await browser.get(location!)).html)).toContain("did not finish");
  });
});

describe("typing the code", () => {
  it("opens a new account under the name in Telegram, and the page that was asked for", async () => {
    const browser = new Browser("uz-UZ,uz;q=0.9");
    const ali = meet("Ali", { last_name: "Valiyev", username: "ali_v" });
    const { code, type } = await askForCode(browser, ali, "/datasets?page=2");
    const done = await type(` ${code.slice(0, 3)} ${code.slice(3)} `); // as people paste it
    expect([done.status, done.location]).toEqual([303, "/datasets?page=2"]);

    const settings = (await browser.get("/settings")).html;
    expect(settings).toContain('<html lang="uz"');
    expect(settings).toContain('value="Ali Valiyev"');
    expect(settings).toMatch(/<dd[^>]*>Telegram</);
    const [id] = accountsOf(ali);
    expect(sql(`select email is null, raw_app_meta_data->>'provider' from auth.users
      where id = '${id}'`)).toBe("t|keycloak");

    // Nothing of the attempt is left, and scripts cannot read what is.
    const names = [...browser.cookies.keys()];
    expect(names.filter((name) => /verifier|telegram|next/.test(name))).toEqual([]);
    const session = browser.setCookieHeaders.filter((h) => /^dataanalix-auth[^=]*=[^;]/.test(h));
    expect(session.length).toBeGreaterThan(0);
    for (const header of session) expect(header.toLowerCase()).toContain("httponly");
    for (const path of ["/login", "/login/telegram"]) {
      expect((await browser.get(path)).location).toBe("/dashboard");
    }
  });

  it("brings the same person back to the same account, and nobody else", async () => {
    const [vali, soli] = [meet("Vali"), meet("Vali")]; // the same name
    for (const person of [vali, vali, soli]) {
      const { code, type } = await askForCode(new Browser(), person);
      expect((await type(code)).location).toBe("/dashboard");
    }
    expect(accountsOf(vali)).toHaveLength(1);
    expect(accountsOf(soli)).toHaveLength(1);
    expect(accountsOf(vali)).not.toEqual(accountsOf(soli));
  });

  it("never leads to another site", async () => {
    for (const next of ["https://evil.test/", "//evil.test"]) {
      const { code, type } = await askForCode(new Browser(), meet("Zafar"), next);
      expect((await type(code)).location).toBe("/dashboard");
    }
  });

  it("refuses a wrong code in place, and after five of them the right one too", async () => {
    const browser = new Browser("en-US");
    const guest = meet("Guest");
    const { code, type } = await askForCode(browser, guest);
    for (const incomplete of ["", "12", "abcdef", `${code}1`]) {
      expect(alert((await type(incomplete)).html)).toContain("That code is not right");
    }
    for (let i = 1; i <= 5; i++) {
      const page = await type(otherThan(code));
      expect(page.status).toBe(200);
      expect(alert(page.html)).toContain(i < 5 ? "That code is not right" : "no longer works");
      expect(page.html).toContain(`value="${otherThan(code)}"`);
    }
    expect(alert((await type(code)).html)).toContain("This code no longer works");
    expect(accountsOf(guest)).toEqual([]);

    const again = await askForCode(browser, guest); // the same browser gets a new one
    expect((await again.type(again.code)).location).toBe("/dashboard");
  });

  it("accepts only the latest code, only once, and only where it was asked for", async () => {
    const [mine, victim] = [new Browser("en-US"), new Browser("en-US")];
    const [me, other] = [meet("Me"), meet("Other")];
    const first = await askForCode(mine, me);
    const second = await askForCode(mine, me);
    if (first.code !== second.code) {
      expect(alert((await second.type(first.code)).html)).toContain("not right");
    }
    // In another browser it is just a wrong number, also when that one waits for its own code.
    const theirs = await askForCode(victim, other);
    if (theirs.code !== second.code) {
      expect(alert((await theirs.type(second.code)).html)).toContain("not right");
    }
    const secret = mine.cookies.get("dataanalix-telegram")!;
    expect((await second.type(second.code)).location).toBe("/dashboard");
    const thief = new Browser("en-US"); // even with everything this browser had
    thief.cookies.set("dataanalix-telegram", secret);
    const used = await thief.submit("/login/telegram", 'name="code"', { code: second.code });
    expect(alert(used.html)).toContain("This code no longer works");
  });
});

describe("the two addresses only Supabase calls", () => {
  const basic = (secret: string) => `Basic ${btoa(`dataanalix:${secret}`)}`;
  const call = (path: string, init?: RequestInit) => fetch(`${APP}${SERVICE}${path}`, init);

  it("answer nobody who does not know the shared secret", async () => {
    const body = new URLSearchParams({ code: "x".repeat(43), grant_type: "authorization_code" });
    for (const authorization of ["", basic(""), basic("wrong"), "Bearer x"]) {
      const token = await call("/token", { method: "POST", headers: { authorization }, body });
      const person = await call("/userinfo", { headers: { authorization } });
      expect([authorization, token.status, person.status]).toEqual([authorization, 401, 401]);
      expect(await token.text()).not.toMatch(/access_token|sub/);
    }
  });

  it("are the only two, and take nothing large", async () => {
    for (const [method, path] of [
      ["GET", "/token"], ["POST", "/userinfo"], ["GET", "/auth"], ["POST", "/start"],
      ["GET", "/..%2F..%2Fusage"],
    ]) { // fmt: skip
      expect([method, path, (await call(path, { method })).status]).toEqual([method, path, 404]);
    }
    const large = await call("/token", { method: "POST", body: "x".repeat(5000) });
    expect(large.status).toBe(413);
    const unknown = new ReadableStream({
      start(stream) {
        stream.enqueue(new TextEncoder().encode("code=x"));
        stream.close();
      },
    });
    const init = { method: "POST", body: unknown, duplex: "half" } as RequestInit;
    expect((await call("/token", init)).status).toBe(413); // a body of a size it does not tell
  });
});
