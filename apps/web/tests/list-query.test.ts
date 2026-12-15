import { describe, expect, it } from "vitest";

import { choice, dateOf, offsetOf, one, query } from "@/lib/list-query";

describe("list query", () => {
  it("takes the first value and tolerates a missing one", () => {
    expect(one({ q: ["a", "b"] }, "q")).toBe("a");
    expect(one({}, "q")).toBe("");
  });

  it("keeps only a choice the page offers, else the default", () => {
    const sorts = ["activity", "name"] as const;
    expect(choice({ sort: "name" }, "sort", sorts)).toBe("name");
    expect(choice({ sort: "'; drop table" }, "sort", sorts)).toBe("activity");
    expect(choice({}, "sort", sorts)).toBe("activity");
  });

  it("reads an offset only when it is a positive number, capped", () => {
    expect(offsetOf({ offset: "24" })).toBe(24);
    expect(offsetOf({ offset: "-5" })).toBe(0);
    expect(offsetOf({ offset: "abc" })).toBe(0);
    expect(offsetOf({ offset: "99999999" })).toBe(100_000);
  });

  it("accepts only a plain date", () => {
    expect(dateOf({ since: "2026-12-15" }, "since")).toBe("2026-12-15");
    expect(dateOf({ since: "15.12.2026" }, "since")).toBe("");
  });

  it("builds an address from what has a value, encoded", () => {
    expect(query({ q: "a b&c", sort: "", offset: 0, limit: 12 })).toBe("?q=a+b%26c&limit=12");
    expect(query({ q: "" })).toBe("");
  });
});
