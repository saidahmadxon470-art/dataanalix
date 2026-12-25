import { afterEach, describe, expect, it, vi } from "vitest";

import { POST as upkeep } from "@/app/api/upkeep/route";
import { POST as token } from "@/app/auth/telegram/protocol/openid-connect/[call]/route";
import { POST as updates } from "@/app/auth/telegram/updates/route";

const api = vi.spyOn(globalThis, "fetch");
afterEach(() => api.mockReset());

const call = (body: string, headers: Record<string, string> = {}) =>
  new Request("https://app.example/x", { method: "POST", body, headers }) as never;

describe("calls of other services", () => {
  it("reach the API with the proof of who calls, and nothing else of the caller", async () => {
    api.mockResolvedValue(Response.json({ method: "sendMessage" }));
    const answer = await updates(
      call('{"update_id":1}', {
        "content-type": "application/json",
        "x-telegram-bot-api-secret-token": "proof",
        cookie: "dataanalix-auth=session",
        authorization: "Bearer x",
      }),
    );
    const [address, sent] = api.mock.calls[0];
    expect(String(address)).toBe("http://127.0.0.1:8000/api/v1/auth/telegram/updates");
    expect(Object.fromEntries(sent!.headers as Headers)).toEqual({
      "content-type": "application/json",
      "x-telegram-bot-api-secret-token": "proof",
    });
    expect(sent!.body).toBe('{"update_id":1}');
    expect(await answer.json()).toEqual({ method: "sendMessage" });
    expect(answer.headers.get("cache-control")).toBe("no-store");
  });

  it("go to the address each of them is for", async () => {
    api.mockImplementation(async () => Response.json({}));
    await token(call("code=x"), { params: Promise.resolve({ call: "token" }) });
    await upkeep(call("", { authorization: "Bearer of the scheduler" }));
    expect(api.mock.calls.map(([address]) => new URL(String(address)).pathname)).toEqual([
      "/api/v1/auth/telegram/token",
      "/api/v1/upkeep",
    ]);
    const proof = new Headers(api.mock.calls[1][1]!.headers);
    expect(proof.get("authorization")).toBe("Bearer of the scheduler");
  });

  it("come back with the API's own refusal", async () => {
    api.mockResolvedValue(Response.json({ error: { code: "unauthorized" } }, { status: 401 }));
    expect((await updates(call("{}"))).status).toBe(401);
  });

  it("are not passed on when they are too long", async () => {
    const params = Promise.resolve({ call: "token" });
    expect((await token(call("x".repeat(4097)), { params })).status).toBe(413);
    // Telegram would bring a refused message again and again.
    expect((await updates(call("x".repeat(65_537)))).status).toBe(200);
    expect(api).not.toHaveBeenCalled();
  });

  it("can be repeated when the API does not answer", async () => {
    api.mockRejectedValue(new TypeError("fetch failed"));
    expect((await updates(call("{}"))).status).toBe(503);
  });
});
