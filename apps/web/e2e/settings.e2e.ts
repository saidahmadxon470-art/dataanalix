/** Settings through the web app: profile, preferences, notifications, avatar, deletion. */
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, grant, loadKeys, logIn } from "./support";

const API = "http://127.0.0.1:8000/api/v1";
const password = randomUUID();
const one = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser("en-US"), token: "" };
const two = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser("en-US"), token: "" };
const doomed = { address: `e2e-${randomUUID()}@example.test`, browser: new Browser("en-US"), token: "" };

// A real 1x1 PNG.
const PNG = Uint8Array.from(
  Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==",
    "base64",
  ),
);

async function prepare(user: typeof one) {
  await admin("/users", {
    method: "POST",
    body: JSON.stringify({ email: user.address, password, email_confirm: true }),
  });
  const { access_token } = await (await grant("password", { email: user.address, password })).json();
  user.token = access_token;
  await logIn(user.browser, user.address, password);
}

const me = async (user: typeof one) =>
  (await fetch(`${API}/me`, { headers: { Authorization: `Bearer ${user.token}` } })).json();

beforeAll(async () => {
  loadKeys();
  await prepare(one);
  await prepare(two);
  await prepare(doomed);
});
afterAll(async () => {
  await deleteUsers([one.address, two.address, doomed.address]);
});

describe("settings page", () => {
  it("has the five sections and the account's own details", async () => {
    const page = await one.browser.get("/settings");
    expect(page.status).toBe(200);
    for (const text of ["Profile", "Preferences", "Notifications", "Security", "Privacy and data"]) {
      expect(page.html).toContain(text);
    }
    expect(page.html).toContain(one.address);
    expect(page.html).toContain("No notifications are sent yet");
    expect(page.html).not.toContain(one.token);
  });

  it("is for signed-in users only", async () => {
    const guest = new Browser();
    expect((await guest.get("/settings")).location).toContain("/login");
    expect((await guest.get("/api/avatar")).location).toContain("/login");
  });
});

describe("profile and preferences", () => {
  it("saves a name, and refuses an empty one", async () => {
    const saved = await one.browser.submit("/settings", 'name="fullName"', { fullName: "  Aziza K.  " });
    expect(saved.status).toBeLessThan(400);
    expect((await me(one)).full_name).toBe("Aziza K.");
    const empty = await one.browser.submit("/settings", 'name="fullName"', { fullName: "   " });
    expect(empty.html).toContain("Enter your name");
    expect((await me(one)).full_name).toBe("Aziza K.");
  });

  it("saves language and theme on the account, so another device gets them", async () => {
    await one.browser.submit("/settings", 'name="theme"', { locale: "uz", theme: "dark" });
    const here = await one.browser.get("/settings");
    expect(here.html).toContain('<html lang="uz" data-theme="dark"');
    expect(here.html).toContain("Sozlamalar");

    const phone = new Browser("en-US");
    await logIn(phone, one.address, password);
    const there = await phone.get("/dashboard");
    expect(there.html).toContain('<html lang="uz" data-theme="dark"');
  });

  it("refuses a theme or language that does not exist", async () => {
    const bad = await one.browser.submit("/settings", 'name="theme"', { locale: "en", theme: "neon" });
    expect(bad.html).not.toContain('data-theme="neon"');
    expect((await me(one)).theme).toBe("dark");
    expect((await me(one)).locale).toBe("uz");
  });

  it("follows the device when the theme is 'system'", async () => {
    await two.browser.submit("/settings", 'name="theme"', { locale: "en", theme: "system" });
    expect((await two.browser.get("/dashboard")).html).toContain('data-theme="system"');
  });

  it("keeps each account's settings to itself", async () => {
    expect((await me(two)).theme).toBe("system");
    expect((await me(two)).full_name).not.toBe("Aziza K.");
  });
});

describe("notifications", () => {
  it("saves the choices", async () => {
    await two.browser.submit("/settings", 'name="notifyUsage"', { notifyProduct: "on" });
    const profile = await me(two);
    expect([profile.notify_product, profile.notify_usage]).toEqual([true, false]);
    const page = await two.browser.get("/settings");
    expect(page.html).toContain("Account and security notices");
  });
});

describe("avatar", () => {
  it("is stored, shown to its owner only, and removed", async () => {
    const put = await two.browser.request("/api/avatar", {
      method: "PUT",
      body: PNG,
      headers: { "content-type": "image/png" },
    });
    expect(put.status).toBe(204);
    expect((await me(two)).has_avatar).toBe(true);
    const shown = await two.browser.request("/api/avatar");
    expect(shown.status).toBe(200);
    expect((await one.browser.request("/api/avatar")).status).toBe(404); // theirs is not mine
    const bad = await two.browser.request("/api/avatar", {
      method: "PUT",
      body: "<svg/>",
      headers: { "content-type": "image/svg+xml" },
    });
    expect(bad.status).toBe(415);
    const removed = await two.browser.request("/api/avatar", { method: "DELETE" });
    expect(removed.status).toBe(204);
    expect((await me(two)).has_avatar).toBe(false);
  });
});

describe("security", () => {
  it("shows no secrets and records what was done", async () => {
    const events = await (
      await fetch(`${API}/me/events`, { headers: { Authorization: `Bearer ${one.token}` } })
    ).json();
    expect(Array.isArray(events)).toBe(true);
    const page = await one.browser.get("/settings");
    expect(page.html).not.toContain(password);
  });
});

describe("account deletion", () => {
  it("needs the account's own email", async () => {
    const wrong = await doomed.browser.submit("/settings", 'name="confirmEmail"', {
      confirmEmail: "someone@example.test",
    });
    expect(wrong.status).toBeLessThan(400);
    expect(wrong.html).toContain("not this account");
    expect((await me(doomed)).id).toBeTruthy();
  });

  it("deletes the account and signs out, and the same login no longer works", async () => {
    const done = await doomed.browser.submit("/settings", 'name="confirmEmail"', {
      confirmEmail: doomed.address,
    });
    expect(done.status).toBeLessThan(400);
    expect((done.location ?? done.html)).toContain("reason=deleted");
    const again = await grant("password", { email: doomed.address, password });
    expect(again.status).toBe(400);
    expect((await doomed.browser.get("/settings")).location ?? "").toContain("/login");
  });
});
