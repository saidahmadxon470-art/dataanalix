import { describe, expect, it } from "vitest";

import robots from "@/app/robots";
import sitemap from "@/app/sitemap";
import { redirectFor } from "@/lib/auth/routes";

describe("what search engines are told", () => {
  it("lists only pages that open without signing in", () => {
    for (const { url } of sitemap()) {
      expect(redirectFor(new URL(url).pathname, "", false, false)).toBeNull();
    }
    expect(redirectFor("/robots.txt", "", false, false)).toBeNull();
    expect(redirectFor("/sitemap.xml", "", false, false)).toBeNull();
  });

  it("keeps the private pages out", () => {
    expect([robots().rules].flat()[0].disallow).toContain("/dashboard");
  });
});
