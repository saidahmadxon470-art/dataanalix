import { afterEach, describe, expect, it, vi } from "vitest";

import { getApiHealth } from "@/lib/api-health";

const mockFetch = (implementation: () => Promise<Response>) => {
  const fetchMock = vi.fn(implementation);
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
};

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("getApiHealth", () => {
  it("calls the configured API and reports its version", async () => {
    vi.stubEnv("API_URL", "http://api.test:9000");
    const fetchMock = mockFetch(async () => Response.json({ status: "ok", version: "1.2.3" }));

    await expect(getApiHealth()).resolves.toEqual({ reachable: true, version: "1.2.3" });
    expect(String(fetchMock.mock.calls[0]?.at(0))).toBe("http://api.test:9000/api/v1/health");
  });

  it("reports an HTTP error", async () => {
    mockFetch(async () => new Response("", { status: 503 }));

    await expect(getApiHealth()).resolves.toEqual({
      reachable: false,
      reason: "API responded with HTTP 503",
    });
  });

  it("rejects a response with the wrong shape", async () => {
    mockFetch(async () => Response.json({ hello: "world" }));

    await expect(getApiHealth()).resolves.toMatchObject({ reachable: false });
  });

  it("does not leak the network error", async () => {
    mockFetch(async () => {
      throw new Error("ECONNREFUSED internal-host:8000");
    });

    await expect(getApiHealth()).resolves.toEqual({
      reachable: false,
      reason: "API could not be reached",
    });
  });
});
