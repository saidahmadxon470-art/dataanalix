import { readdirSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { isSignInProblem, loginWith, signInProblem } from "@/lib/auth/errors";
import { providerNames } from "@/lib/auth/providers";
import { redirectFor, safeNext } from "@/lib/auth/routes";
import { nameProblem } from "@/lib/auth/validation";
import { isUuid } from "@/lib/format";
import { siteOrigin } from "@/lib/site-origin";
import { hasSessionCookie, isSignInKey } from "@/lib/supabase/cookies";

describe("redirectFor", () => {
  // Every page behind the login, so that none that is added later is forgotten.
  const pages = readdirSync("src/app/(app)", { withFileTypes: true })
    .filter((entry) => entry.isDirectory())
    .map((entry) => `/${entry.name}`);

  it.each([...pages, "/reports/abc"])("sends a guest from %s to login, and back afterwards", (path) => {
    expect(redirectFor(path, "", false, false)).toBe(`/login?next=${encodeURIComponent(path)}`);
  });

  it("says when a session has expired", () => {
    expect(redirectFor("/dashboard", "", false, true)).toBe("/login?next=%2Fdashboard&reason=expired");
  });

  it("keeps a signed-in user away from the login pages", () => {
    expect(redirectFor("/login", "", true, true)).toBe("/dashboard");
    expect(redirectFor("/login/telegram", "?next=%2F", true, true)).toBe("/dashboard");
    expect(redirectFor("/login/telegram", "?next=%2F", false, false)).toBeNull();
  });

  it("leaves other pages alone", () => {
    for (const path of ["/", "/auth/google", "/auth/callback", "/dashboards-are-nice"]) {
      expect(redirectFor(path, "", false, false)).toBeNull();
      expect(redirectFor(path, "", true, true)).toBeNull();
    }
    expect(redirectFor("/dashboard", "", true, true)).toBeNull();
    expect(redirectFor("/login", "", false, true)).toBeNull();
  });
});

describe("ids from the address or a form", () => {
  it("accepts only UUIDs, so nothing else becomes part of an API path", () => {
    expect(isUuid("6f1a2b3c-4d5e-4f60-8a9b-0c1d2e3f4a5b")).toBe(true);
    for (const value of ["..", "../workspaces", "abc", "", undefined, ["x"]]) {
      expect(isUuid(value)).toBe(false);
    }
  });
});

describe("safeNext", () => {
  it("keeps a path on this site", () => {
    expect(safeNext("/workspaces/1?tab=a")).toBe("/workspaces/1?tab=a");
  });

  it.each([
    "https://evil.test",
    "//evil.test",
    "/\\evil.test",
    "javascript:alert(1)",
    "/\tevil",
    "",
    null,
    undefined,
    ["/profile"],
  ])("replaces %j with the dashboard", (value) => expect(safeNext(value)).toBe("/dashboard"));
});

describe("signing in with Google or Telegram", () => {
  it("names what Supabase stores as people know it", () => {
    expect(providerNames(["keycloak", "google"])).toBe("Google, Telegram");
    expect(providerNames(["email", "google"])).toBe("Google"); // had a password once
    expect(providerNames([])).toBe("");
  });

  it.each([
    ["error=access_denied&error_description=The+user+denied", true, "cancelled"],
    ["error=access_denied&error_code=signup_disabled", false, "closed"],
    ["error=access_denied&error_code=user_banned", true, "failed"],
    ["error=server_error&error_description=Database+error+saving+new+user", true, "invitation"],
    ["error=server_error&error_description=Database+error+saving+new+user", false, "failed"],
    ["error=server_error&error_description=Unable+to+exchange+external+code", true, "failed"],
    ["error=invalid_request&error_code=bad_oauth_state", true, "failed"],
    ["", true, "failed"],
  ])("explains %j (invitations: %s) as %s", (answer, inviteOnly, problem) => {
    expect(signInProblem(new URLSearchParams(answer), inviteOnly)).toBe(problem);
  });

  it("shows only problems it has a text for, and keeps the page to open next", () => {
    expect(isSignInProblem("cancelled")).toBe(true);
    for (const forged of ["constructor", "Your account is blocked", ["failed"], undefined]) {
      expect(isSignInProblem(forged)).toBe(false);
    }
    expect(loginWith("failed", "/datasets?page=2")).toBe(
      "/login?problem=failed&next=%2Fdatasets%3Fpage%3D2",
    );
  });

  it("does not take the one-time key of an attempt for a session", () => {
    const names = (...list: string[]) => list.map((name) => ({ name }));
    expect(hasSessionCookie(names("dataanalix-auth"))).toBe(true);
    expect(hasSessionCookie(names("other", "dataanalix-auth.0"))).toBe(true);
    expect(hasSessionCookie(names("dataanalix-auth-code-verifier", "other"))).toBe(false);
    expect(isSignInKey("dataanalix-auth-code-verifier")).toBe(true);
    expect(isSignInKey("dataanalix-auth-flow-1234abcd-code-verifier")).toBe(true);
    for (const other of ["dataanalix-auth", "dataanalix-auth.0", "other-code-verifier"]) {
      expect(isSignInKey(other)).toBe(false);
    }
  });
});

describe("siteOrigin", () => {
  it("is the address the visitor uses, also behind the proxy", () => {
    expect(siteOrigin(new Headers({ host: "localhost:3000" }))).toBe("http://localhost:3000");
    const behindCaddy = {
      host: "web:3000",
      "x-forwarded-host": "app.example.com",
      "x-forwarded-proto": "https, http",
    };
    expect(siteOrigin(new Headers(behindCaddy))).toBe("https://app.example.com");
  });
});

describe("validation", () => {
  it("checks the name", () => {
    expect(nameProblem("Ali")).toBeNull();
    expect(nameProblem("")).toBe("invalidName");
    expect(nameProblem("x".repeat(121))).toBe("invalidName");
  });
});
