import { describe, expect, it } from "vitest";

import { contentSecurityPolicy } from "@/lib/csp";
import { isSameOrigin } from "@/lib/same-origin";

const request = (headers: Record<string, string>) =>
  new Request("https://app.example/api/avatar", { method: "PUT", headers });

describe("isSameOrigin", () => {
  it("accepts the site's own pages", () => {
    expect(isSameOrigin(request({ "sec-fetch-site": "same-origin" }))).toBe(true);
    expect(isSameOrigin(request({ origin: "https://app.example", host: "app.example" }))).toBe(
      true,
    );
  });

  it("refuses other sites, siblings and navigations", () => {
    for (const site of ["cross-site", "same-site", "none"]) {
      expect(isSameOrigin(request({ "sec-fetch-site": site }))).toBe(false);
    }
    expect(isSameOrigin(request({ origin: "https://evil.example", host: "app.example" }))).toBe(
      false,
    );
    expect(isSameOrigin(request({ origin: "https://app.example:8443", host: "app.example" }))).toBe(
      false,
    );
    expect(isSameOrigin(request({ origin: "not a url", host: "app.example" }))).toBe(false);
  });

  it("trusts Sec-Fetch-Site over a matching Origin", () => {
    const headers = { "sec-fetch-site": "cross-site", origin: "https://app.example" };
    expect(isSameOrigin(request({ ...headers, host: "app.example" }))).toBe(false);
  });
});

describe("contentSecurityPolicy", () => {
  const production = contentSecurityPolicy("abc", "https://files.example/storage", false);

  it("lets only nonce-carrying scripts run, and never eval", () => {
    expect(production).toContain("script-src 'self' 'nonce-abc' 'strict-dynamic'");
    expect(production).not.toContain("unsafe-eval");
    expect(production).not.toMatch(/script-src[^;]*unsafe-inline/);
  });

  it("blocks framing, plugins, other form targets and base tag tricks", () => {
    for (const rule of [
      "default-src 'self'",
      "frame-ancestors 'none'",
      "object-src 'none'",
      "base-uri 'self'",
      "form-action 'self'",
      "connect-src 'self' https://files.example;",
      "upgrade-insecure-requests",
    ]) {
      expect(production).toContain(rule);
    }
  });

  it("only the development server may evaluate code or use a socket", () => {
    const development = contentSecurityPolicy("abc", "http://127.0.0.1:55321", true);
    expect(development).toContain("'unsafe-eval'");
    expect(development).not.toContain("upgrade-insecure-requests");
  });
});
