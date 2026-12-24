import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { APP, Browser } from "./browser";
import {
  auth, confirmed, createUser, deleteUsers, keys, loadKeys, logIn, sql, SUPABASE,
} from "./support"; // fmt: skip

const email = `e2e-${randomUUID()}@example.test`;
const otherEmail = `e2e-${randomUUID()}@example.test`;
const stranger = `e2e-${randomUUID()}@example.test`;

beforeAll(async () => {
  loadKeys();
  await createUser(email, { full_name: "Aziza Karimova" });
  await createUser(otherEmail);
});
afterAll(() => deleteUsers([email, otherEmail, stranger]));

const alert = (html: string) => /role="alert"[^>]*>([^<]*)</.exec(html)?.[1];

describe("before signing in", () => {
  it("sends guests from protected pages to login without rendering them", async () => {
    for (const path of ["/dashboard", "/projects", "/analyst", "/settings"]) {
      const page = await new Browser().get(path);
      expect(page.status).toBe(307);
      expect(page.location).toBe(`/login?next=${encodeURIComponent(path)}`);
    }
  });

  it("offers Google first, then Telegram, and nothing to type", async () => {
    const { html } = await new Browser("en-US").get("/login?next=/datasets");
    const at = (text: string) => html.indexOf(text);
    expect(at("Continue with Google")).toBeGreaterThan(0);
    expect(at("Continue with a Telegram code")).toBeGreaterThan(at("Continue with Google"));
    expect(html).toContain('href="/auth/google?next=%2Fdatasets"');
    expect(html).toContain('href="/auth/telegram?next=%2Fdatasets"');
    expect(html).not.toMatch(/type="(password|email|text)"/);
  });

  // Whether the local Supabase has keys for it depends on .env: both answers are checked.
  // Signing in with Telegram: telegram.e2e.ts.
  it("leads to Google, or says that it is not set up", async () => {
    const supabase = await fetch(`${SUPABASE}/auth/v1/authorize?provider=google`, {
      redirect: "manual",
    });
    const browser = new Browser("en-US");
    const page = await browser.get("/auth/google?next=/datasets");
    expect(page.status).toBe(307);
    if (supabase.status === 302) {
      const address = new URL(page.location!);
      expect(address.href.startsWith("https://accounts.google.com/")).toBe(true);
      expect(address.searchParams.get("redirect_uri")).toBe(`${SUPABASE}/auth/v1/callback`);
      expect(address.searchParams.get("redirect_to")).toBe(`${APP}/auth/callback`);
      expect(decodeURIComponent(address.href)).not.toContain("/datasets"); // stays with us
    } else {
      expect(page.location).toBe("/login?problem=notSetUp&next=%2Fdatasets");
      expect(alert((await browser.get(page.location!)).html)).toContain("not set up yet");
    }
  });

  it("knows no other way: not another provider, and not the old password pages", async () => {
    for (const path of [
      "/auth/facebook", "/auth/keycloak", "/auth/email", "/auth/confirm", "/signup",
      "/verify-email", "/forgot-password", "/reset-password",
    ]) { // fmt: skip
      expect([path, (await new Browser().get(path)).status]).toEqual([path, 404]);
    }
  });

  it("cannot be gone around by asking Supabase for a password or an emailed link", async () => {
    const password = randomUUID();
    for (const [path, body] of [
      ["/signup", { email: stranger, password }],
      ["/token?grant_type=password", { email, password }],
      ["/otp", { email }],
      ["/recover", { email }],
    ] as const) {
      const answer = await auth(path, body);
      expect([path, answer.ok]).toEqual([path, false]);
    }
    expect(sql(`select count(*) from auth.users where email = '${stranger}'`)).toBe("0");
  });
});

describe("coming back from Google", () => {
  it("opens the page that was asked for", async () => {
    const browser = new Browser();
    expect((await logIn(browser, email, "/datasets?page=2")).location).toBe("/datasets?page=2");
    expect((await browser.get("/datasets")).status).toBe(200);
  });

  it("never leads to another site", async () => {
    for (const next of ["https://evil.test/", "//evil.test", "/\\evil.test"]) {
      expect((await logIn(new Browser(), email, next)).location).toBe("/dashboard");
    }
    const forged = new Browser();
    const back = await confirmed(forged, email);
    forged.cookies.set("dataanalix-next", encodeURIComponent("https://evil.test/"));
    expect((await forged.get(back)).location).toBe("/dashboard");
  });

  it("works only in the browser that started, and only once", async () => {
    const mine = new Browser();
    const back = await confirmed(mine, email);
    // The address in someone else's browser, one that is itself in the middle of signing in.
    const victim = new Browser();
    await confirmed(victim, otherEmail);
    for (const other of [new Browser(), victim]) {
      expect((await other.get(back)).location).toBe("/login?problem=failed&next=%2Fdashboard");
      expect((await other.get("/dashboard")).status).toBe(307);
    }
    const again = new Browser();
    const second = await confirmed(again, email);
    expect((await again.get(second)).location).toBe("/dashboard");
    expect((await again.get(second)).location).toContain("problem=failed");
    expect((await again.get("/dashboard")).status).toBe(200); // still signed in
  });

  it("says why there is no session, in its own words, and lets the visitor try again", async () => {
    const browser = new Browser("en-US");
    for (const [answer, text] of [
      ["error=access_denied&error_description=user+denied", "Signing in was cancelled."],
      ["error=server_error&error_description=Database+error+saving+new+user", "did not finish"],
      ["error=access_denied&error_code=signup_disabled", "New accounts cannot be opened"],
      ["", "did not finish"],
    ]) {
      await browser.get("/auth/google?next=/datasets");
      const { location } = await browser.get(`/auth/callback?${answer}`);
      const page = await browser.get(location!);
      expect(alert(page.html)).toContain(text);
      expect(page.html).not.toMatch(/user denied|Database error/);
      expect(page.html).toContain('href="/auth/google?next=%2Fdatasets"');
    }
    const forged = await browser.get("/login?problem=Your+account+is+blocked");
    expect(alert(forged.html)).toBeUndefined();
  });

  it("an unfinished attempt is not an expired session", async () => {
    const browser = new Browser();
    await browser.get("/auth/google");
    expect([...browser.cookies.keys()]).toContain("dataanalix-auth-code-verifier");
    expect((await browser.get("/dashboard")).location).toBe("/login?next=%2Fdashboard");
  });
});

describe("signed in", () => {
  const me = new Browser("uz-UZ,uz;q=0.9");
  let workspaceUrl: string;
  let projectUrl: string;

  it("a first sign-in opens an empty dashboard, in the language of the browser", async () => {
    sql(`update auth.users set created_at = now() where email = '${email}'`);
    expect((await logIn(me, email)).location).toBe("/dashboard");
    const page = await me.get("/dashboard");
    expect(page.status).toBe(200);
    expect(page.html).toContain("Aziza Karimova");
    expect(page.html).toContain("Hozircha loyiha yo");
  });

  it("keeps every sign-in cookie out of reach of scripts", () => {
    const session = me.setCookieHeaders.filter((h) => /^dataanalix-(auth|next)[^=]*=[^;]/.test(h));
    expect(session.length).toBeGreaterThan(2); // the session, the one-time key, the next page
    for (const header of session) {
      expect(header.toLowerCase()).toContain("httponly");
      expect(header.toLowerCase()).toContain("samesite=lax");
    }
    const left = [...me.cookies.keys()].filter((name) => /verifier|next/.test(name));
    expect(left).toEqual([]);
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
    await me.submit("/settings", 'name="fullName"', { fullName: "Aziza K." });
    await me.submit("/settings", 'name="theme"', { locale: "en", theme: "system" });
    const page = await me.get("/settings");
    expect(page.html).toContain('<html lang="en"');
    expect(page.html).toContain("Account created");
    expect(page.html).toContain('value="Aziza K."');
    expect(page.html).toContain(email);
  });

  it("keeps signed-in users away from the login page", async () => {
    expect((await me.get("/login")).location).toBe("/dashboard");
  });

  it("hides one user's projects and workspaces from another", async () => {
    const other = new Browser();
    expect((await logIn(other, otherEmail, projectUrl)).location).toBe(projectUrl);
    for (const path of [projectUrl, workspaceUrl, "/dashboard", "/projects"]) {
      const page = await other.get(path);
      expect(page.html).not.toContain("Savdo tahlili");
      expect(page.html).not.toContain("Marketing");
    }
  });

  it("logs out here, and the session is gone at Supabase too", async () => {
    const [cookie] = [...me.cookies].filter(([name]) => name.startsWith("dataanalix-auth"));
    const session = JSON.parse(
      Buffer.from(cookie[1].replace("base64-", ""), "base64url").toString(),
    );
    const page = await me.submit("/dashboard", "Log out");
    expect(page.location).toBe("/login?reason=signedout");
    expect([...me.cookies.keys()].filter((k) => k.startsWith("dataanalix-auth"))).toEqual([]);
    expect((await me.get("/dashboard")).status).toBe(307);
    const revoked = await auth("/token?grant_type=refresh_token", {
      refresh_token: session.refresh_token,
    });
    expect(revoked.status).toBe(400);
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

  it("does not show the secret key anywhere on the login page", async () => {
    expect((await new Browser().get("/login")).html).not.toContain(keys.SECRET_KEY);
  });
});
