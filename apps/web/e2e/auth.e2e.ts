import { execSync } from "node:child_process";
import { randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { APP, Browser } from "./browser";

const SUPABASE = "http://127.0.0.1:55321";
const MAIL = "http://127.0.0.1:55324/api/v1";
const root = fileURLToPath(new URL("../../../", import.meta.url));

const email = `e2e-${randomUUID()}@example.test`;
const otherEmail = `e2e-${randomUUID()}@example.test`;
const password = randomUUID();
const newPassword = randomUUID();

let keys: { PUBLISHABLE_KEY: string; SECRET_KEY: string };

const admin = (path: string, init: RequestInit = {}) =>
  fetch(`${SUPABASE}/auth/v1/admin${path}`, {
    ...init,
    headers: {
      apikey: keys.SECRET_KEY,
      Authorization: `Bearer ${keys.SECRET_KEY}`,
      "Content-Type": "application/json",
    },
  });

const grant = async (type: string, body: object) =>
  fetch(`${SUPABASE}/auth/v1/token?grant_type=${type}`, {
    method: "POST",
    headers: { apikey: keys.PUBLISHABLE_KEY, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

/** The confirmation link from the newest email sent to `to`. */
async function emailedLink(to: string, type: "email" | "recovery"): Promise<string> {
  for (let attempt = 0; attempt < 40; attempt++) {
    const search = await (await fetch(`${MAIL}/search?query=to:${to}`)).json();
    for (const { ID } of search.messages) {
      const { HTML } = await (await fetch(`${MAIL}/message/${ID}`)).json();
      const link = /href="([^"]*auth\/confirm[^"]*)"/.exec(HTML)?.[1]?.replace(/&amp;/g, "&");
      if (link?.endsWith(`type=${type}`)) {
        expect(link.startsWith(APP)).toBe(true);
        return link.slice(APP.length);
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`No ${type} email for the test address`);
}

const logIn = (browser: Browser, address: string, secret: string, next = "/dashboard") =>
  browser.submit(`/login?next=${encodeURIComponent(next)}`, 'name="password"', {
    email: address,
    password: secret,
  });

beforeAll(async () => {
  const output = execSync("npx supabase status -o json", { cwd: root, encoding: "utf8" });
  keys = JSON.parse(output.slice(output.indexOf("{")));
});

afterAll(async () => {
  const { users } = await (await admin("/users?per_page=1000")).json();
  for (const user of users) {
    if ([email, otherEmail].includes(user.email)) {
      await admin(`/users/${user.id}`, { method: "DELETE" });
    }
  }
});

describe("authentication", () => {
  const me = new Browser();
  let recoveryForm: [string, string][];
  let workspaceUrl: string;
  let projectUrl: string;

  it("sends guests from protected pages to login without rendering them", async () => {
    for (const path of ["/dashboard", "/projects", "/analyst", "/settings", "/reset-password"]) {
      const page = await new Browser().get(path);
      expect(page.status).toBe(307);
      expect(page.location?.startsWith("/login")).toBe(true);
    }
  });

  it("rejects bad sign-up input", async () => {
    const page = await me.submit("/signup", 'name="confirmPassword"', {
      fullName: "Test",
      email,
      password: "long-enough-1",
      confirmPassword: "long-enough-2",
    });
    expect(page.status).toBe(200);
    expect(page.html).toContain('role="alert"');
  });

  it("signs up and asks to confirm the email", async () => {
    const page = await me.submit("/signup", 'name="confirmPassword"', {
      fullName: "Aziza Karimova",
      email,
      password,
      confirmPassword: password,
    });
    expect([page.status, page.location]).toEqual([303, "/verify-email"]);
    expect((await me.get("/dashboard")).status).toBe(307);
  });

  it("does not sign in before the email is confirmed", async () => {
    const page = await logIn(me, email, password);
    expect(page.location).toBe("/verify-email?reason=unconfirmed");
  });

  it("confirms only when the button is pressed, and only once", async () => {
    const link = await emailedLink(email, "email");
    // Opening the link (as a mail scanner would) changes nothing.
    await new Browser().get(link);

    const confirmed = await me.submit(link, 'name="token_hash"');
    expect([confirmed.status, confirmed.location]).toEqual([303, "/dashboard"]);

    const again = await new Browser().submit(link, 'name="token_hash"');
    expect(again.status).toBe(200);
    expect(again.html).toContain('role="alert"');
  });

  it("keeps the session in cookies that scripts cannot read", () => {
    const session = me.setCookieHeaders.filter((h) => /^dataanalix-auth[^=]*=base64/.test(h));
    expect(session.length).toBeGreaterThan(0);
    for (const header of session) {
      expect(header.toLowerCase()).toContain("httponly");
      expect(header.toLowerCase()).toContain("samesite=lax");
    }
  });

  it("shows an empty dashboard with real counts to a new user", async () => {
    const page = await me.get("/dashboard");
    expect(page.status).toBe(200);
    expect(page.html).toContain("Aziza Karimova");
    expect(page.html).toContain("Hozircha loyiha yo");
  });

  it("creates a first project, and the workspace it needs", async () => {
    const created = await me.submit("/projects", 'name="projectName"', {
      projectName: "Savdo tahlili",
      description: "Choraklik savdo",
    });
    expect(created.status).toBe(303);
    projectUrl = created.location!;
    expect(projectUrl).toMatch(/^\/projects\/[0-9a-f-]{36}$/);
    expect((await me.get(projectUrl)).html).toContain("Choraklik savdo");
    expect((await me.get("/dashboard")).html).toContain("Savdo tahlili");

    const projects = await me.get("/projects");
    workspaceUrl = /href="(\/workspaces\/[0-9a-f-]{36})"/.exec(projects.html)![1];
    expect((await me.get(workspaceUrl)).html).toContain("Savdo tahlili");
  });

  it("creates a named workspace", async () => {
    await me.submit("/projects", 'name="workspaceName"', { workspaceName: "Marketing" });
    expect((await me.get("/projects")).html).toContain("Marketing");
  });

  it("serves every section of the app", async () => {
    for (const path of ["/datasets", "/analyst", "/history", "/settings"]) {
      const page = await me.get(path);
      expect([path, page.status]).toEqual([path, 200]);
      expect(page.html).toContain('aria-current="page"');
    }
    expect((await me.get("/profile")).location).toBe("/settings");
    expect((await me.get("/projects/..%2Fworkspaces")).html).not.toContain("Savdo tahlili");
  });

  it("updates the profile and switches language", async () => {
    await me.submit("/settings", 'name="fullName"', { fullName: "Aziza K.", locale: "en" });
    const page = await me.get("/settings");
    expect(page.html).toContain('<html lang="en"');
    expect(page.html).toContain("Account created");
    expect(page.html).toContain('value="Aziza K."');
    expect(page.html).toContain(email);
  });

  it("keeps signed-in users away from login and sign-up", async () => {
    for (const path of ["/login", "/signup", "/forgot-password"]) {
      expect((await me.get(path)).location).toBe("/dashboard");
    }
  });

  it("does not let a password session set a new password", async () => {
    const page = await me.get("/reset-password");
    expect(page.status).toBe(200);
    expect(page.html).not.toContain('name="confirmPassword"');
  });

  it("hides one user's projects and workspaces from another", async () => {
    await admin("/users", {
      method: "POST",
      body: JSON.stringify({ email: otherEmail, password, email_confirm: true }),
    });
    const other = new Browser();
    expect((await logIn(other, otherEmail, password, projectUrl)).location).toBe(projectUrl);
    for (const path of [projectUrl, workspaceUrl, "/dashboard", "/projects"]) {
      const page = await other.get(path);
      expect(page.html).not.toContain("Savdo tahlili");
      expect(page.html).not.toContain("Marketing");
    }
  });

  it("sends a signed-in user a password link from settings", async () => {
    const page = await me.submit("/settings", "Email me a password link");
    expect(page.status).toBe(200);
    expect(page.html).toContain("Check your email for the link.");
    const link = await emailedLink(email, "recovery");
    expect((await me.submit(link, 'name="token_hash"')).location).toBe("/reset-password");
  });

  it("logs out", async () => {
    const page = await me.submit("/dashboard", "Log out");
    expect(page.location).toBe("/login?reason=signedout");
    expect([...me.cookies.keys()].filter((k) => k.startsWith("dataanalix-auth"))).toEqual([]);
    expect((await me.get("/dashboard")).status).toBe(307);
  });

  it("gives the same answer for a wrong password and an unknown account", async () => {
    const message = (html: string) => /role="alert"[^>]*>([^<]*)</.exec(html)?.[1];
    const wrong = await logIn(new Browser(), email, "not-the-password");
    const unknown = await logIn(new Browser(), `nobody-${randomUUID()}@example.test`, password);
    expect(message(wrong.html)).toBeTruthy();
    expect(message(wrong.html)).toBe(message(unknown.html));
  });

  it("never redirects to another site after login", async () => {
    const page = await logIn(new Browser(), email, password, "https://evil.test/");
    expect(page.location).toBe("/dashboard");
  });

  it("resets a forgotten password and ends other sessions", async () => {
    const elsewhere = await (await grant("password", { email, password })).json();
    await new Promise((resolve) => setTimeout(resolve, 1500));
    await fetch(`${MAIL}/messages`, { method: "DELETE" });
    const recovering = new Browser();
    await recovering.submit("/forgot-password", 'name="email"', { email });

    const link = await emailedLink(email, "recovery");
    // Opened on a different device from the one that asked for it.
    const otherDevice = new Browser();
    const confirmed = await otherDevice.submit(link, 'name="token_hash"');
    expect(confirmed.location).toBe("/reset-password");

    const form = await otherDevice.get("/reset-password");
    recoveryForm = Browser.hiddenFields(form.html, 'name="confirmPassword"');
    const saved = await otherDevice.post("/reset-password", [
      ...recoveryForm,
      ["password", newPassword],
      ["confirmPassword", newPassword],
    ]);
    expect(saved.location).toBe("/dashboard?notice=password-updated");

    expect((await grant("password", { email, password })).status).toBe(400);
    expect((await grant("password", { email, password: newPassword })).status).toBe(200);
    const revoked = await grant("refresh_token", { refresh_token: elsewhere.refresh_token });
    expect(revoked.status).toBe(400);
  });

  it("refuses the reset action itself when replayed from a password session", async () => {
    const browser = new Browser();
    await logIn(browser, email, newPassword);
    browser.cookies.set("dataanalix-recovery", `9999999999.${"forged".repeat(7)}`);
    const page = await browser.post("/reset-password", [
      ...recoveryForm,
      ["password", "attacker-chosen-1"],
      ["confirmPassword", "attacker-chosen-1"],
    ]);
    expect(page.status).toBe(200);
    expect((await grant("password", { email, password: newPassword })).status).toBe(200);
  });

  it("does not let a password session change the password through Supabase itself", async () => {
    const session = await (await grant("password", { email, password: newPassword })).json();
    const response = await fetch(`${SUPABASE}/auth/v1/user`, {
      method: "PUT",
      headers: {
        apikey: keys.PUBLISHABLE_KEY,
        Authorization: `Bearer ${session.access_token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ password: "attacker-chosen-2" }),
    });
    expect(response.status).toBe(400);
    expect((await grant("password", { email, password: newPassword })).status).toBe(200);
  });

  it("emails a working reset link to an account created without sign-up details", async () => {
    const browser = new Browser();
    await browser.submit("/forgot-password", 'name="email"', { email: otherEmail });
    const link = await emailedLink(otherEmail, "recovery");
    const confirmed = await browser.submit(link, 'name="token_hash"');
    expect(confirmed.location).toBe("/reset-password");
  });

  it("handles an expired session", async () => {
    const stale = new Browser();
    const session = {
      access_token: "eyJhbGciOiJFUzI1NiJ9.eyJleHAiOjF9.x",
      refresh_token: "revoked-token",
      expires_at: 1,
      token_type: "bearer",
      user: {},
    };
    const value = Buffer.from(JSON.stringify(session)).toString("base64url");
    stale.cookies.set("dataanalix-auth", `base64-${value}`);

    const page = await stale.get("/dashboard");
    expect(page.status).toBe(307);
    expect(page.location).toBe("/login?next=%2Fdashboard&reason=expired");
    expect(stale.cookies.has("dataanalix-auth")).toBe(false);
  });
});
