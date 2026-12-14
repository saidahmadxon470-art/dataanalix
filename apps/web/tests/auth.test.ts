import { describe, expect, it } from "vitest";

import { authErrorKey } from "@/lib/auth/errors";
import { createRecoveryTicket, isRecoveryTicket } from "@/lib/auth/recovery";
import { redirectFor, safeNext } from "@/lib/auth/routes";
import { emailProblem, nameProblem, passwordProblem } from "@/lib/auth/validation";
import { isUuid } from "@/lib/format";
import { dictionaries } from "@/lib/i18n/dictionaries";

describe("redirectFor", () => {
  it.each(["/dashboard", "/projects/abc", "/datasets", "/analyst", "/history", "/settings"])("sends a guest from %s to login", (path) => {
    expect(redirectFor(path, "", false, false)).toBe(`/login?next=${encodeURIComponent(path)}`);
  });

  it("says when a session has expired", () => {
    expect(redirectFor("/dashboard", "", false, true)).toBe("/login?next=%2Fdashboard&reason=expired");
    expect(redirectFor("/reset-password", "", false, false)).toBe("/login");
  });

  it.each(["/login", "/signup", "/forgot-password", "/verify-email"])(
    "keeps a signed-in user away from %s",
    (path) => expect(redirectFor(path, "", true, true)).toBe("/dashboard"),
  );

  it("leaves other pages alone", () => {
    for (const path of ["/", "/auth/confirm", "/dashboards-are-nice"]) {
      expect(redirectFor(path, "", false, false)).toBeNull();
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
    undefined,
    ["/profile"],
  ])("replaces %j with the dashboard", (value) => expect(safeNext(value)).toBe("/dashboard"));
});

describe("password reset ticket", () => {
  const secret = "a".repeat(32);
  const now = 1_000_000;
  const ticket = createRecoveryTicket("session-1", secret, now);

  it("is accepted for its own session, for a short time", () => {
    expect(isRecoveryTicket(ticket, "session-1", secret, now + 60)).toBe(true);
    expect(isRecoveryTicket(ticket, "session-1", secret, now + 3600)).toBe(false);
  });

  it("cannot be moved, extended or forged", () => {
    const [expires, signature] = ticket.split(".");
    expect(isRecoveryTicket(ticket, "session-2", secret, now)).toBe(false);
    expect(isRecoveryTicket(`${Number(expires) + 999}.${signature}`, "session-1", secret, now)).toBe(false);
    expect(isRecoveryTicket(ticket, "session-1", "b".repeat(32), now)).toBe(false);
    expect(isRecoveryTicket(undefined, "session-1", secret, now)).toBe(false);
    expect(isRecoveryTicket(ticket, "", secret, now)).toBe(false);
  });
});

describe("validation", () => {
  it("checks email, name and password", () => {
    expect(emailProblem("a@b.test")).toBeNull();
    expect(emailProblem("a@b")).toBe("invalidEmail");
    expect(nameProblem("")).toBe("invalidName");
    expect(passwordProblem("long-enough", "long-enough")).toBeNull();
    expect(passwordProblem("short", "short")).toBe("passwordShort");
    expect(passwordProblem("x".repeat(73), "x".repeat(73))).toBe("passwordLong");
    expect(passwordProblem("long-enough", "different-one")).toBe("passwordMismatch");
  });
});

describe("authErrorKey", () => {
  it("maps Supabase errors without repeating their text", () => {
    expect(authErrorKey({ code: "invalid_credentials", status: 400 })).toBe("invalidCredentials");
    expect(authErrorKey({ status: 429 })).toBe("rateLimit");
    expect(authErrorKey({ status: 500 })).toBe("unavailable");
    expect(authErrorKey({})).toBe("unavailable");
    expect(authErrorKey({ code: "something_new", status: 400 })).toBe("generic");
  });
});

describe("translations", () => {
  const keys = (value: object, prefix = ""): string[] =>
    Object.entries(value).flatMap(([k, v]) =>
      typeof v === "string" ? (v.trim() ? [prefix + k] : []) : keys(v, `${prefix}${k}.`),
    );

  it("has every text in both languages", () => {
    expect(keys(dictionaries.uz)).toEqual(keys(dictionaries.en));
  });
});
