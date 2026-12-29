// @vitest-environment node
// jsdom has no File.stream(), which compressing needs; browsers and Node have it.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { sendFile } from "@/lib/send-file";

const file = new File(["a,b\n1,2\n"], "Savdo 2026.csv", { type: "application/vnd.ms-excel" });
const address = {
  dataset_id: "d1",
  url: "https://files.example/put?token=t",
  content_type: "text/csv",
};
const refusal = (status: number, code: string) => Response.json({ error: { code } }, { status });

/** Stands in for the browser's request that sends the file. */
class Sender {
  static last: Sender | null;
  static answers = true;
  upload: { onprogress?: (event: object) => void } = {};
  status = 0;
  responseText = "";
  headers: Record<string, string> = {};
  request = "";
  body: unknown;
  onload = () => {};
  onerror = () => {};
  onabort = () => {};
  constructor() {
    Sender.last = this;
  }
  open(method: string, url: string) {
    this.request = `${method} ${url}`;
  }
  setRequestHeader(name: string, value: string) {
    this.headers[name] = value;
  }
  send(body: unknown) {
    this.body = body;
    if (Sender.answers) queueMicrotask(() => this.finish(200));
  }
  finish(status: number, text = "") {
    this.upload.onprogress?.({ lengthComputable: true, loaded: 4, total: 8 });
    this.status = status;
    this.responseText = text;
    this.onload();
  }
  abort() {
    this.onabort();
  }
}

let site: ReturnType<typeof vi.fn>;
const asked = () => site.mock.calls.map(([path, init]) => `${init.method} ${path}`);
const start = "POST /api/uploads/p1";
const finish = "POST /api/datasets/d1/upload";
const giveUp = "DELETE /api/datasets/d1/upload";
const sender = () => vi.waitFor(() => Sender.last?.body === file ? Sender.last : Promise.reject());
/** The try after a cut, which comes after a while. */
const next = async () => {
  Sender.last = null;
  await vi.advanceTimersByTimeAsync(10_000);
  return sender();
};

beforeEach(() => {
  Sender.answers = true;
  Sender.last = null;
  site = vi.fn(async (path: string, init: RequestInit) => {
    if (path.startsWith("/api/uploads/")) return Response.json(address, { status: 201 });
    return Response.json(init.method === "DELETE" ? null : { id: "d1", name: "Savdo 2026" });
  });
  vi.stubGlobal("fetch", site);
  vi.stubGlobal("XMLHttpRequest", Sender);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("sending a file", () => {
  it("asks where it goes, sends it there and asks for the check", async () => {
    const sent = vi.fn();
    const outcome = await sendFile(file, "p1", new AbortController().signal, sent);

    expect(outcome).toEqual({ dataset: { id: "d1", name: "Savdo 2026" } });
    expect(asked()).toEqual([start, finish]);
    expect(JSON.parse(site.mock.calls[0][1].body)).toEqual({
      filename: "Savdo 2026.csv",
      size_bytes: 8,
      content_type: "application/vnd.ms-excel",
    });
    // What Windows calls a CSV is not what the storage takes: the server says what to call it.
    const { request, headers, body } = await sender();
    expect([request, headers]).toEqual([`PUT ${address.url}`, { "Content-Type": "text/csv" }]);
    expect(body).toBe(file);
    expect(sent.mock.calls).toEqual([[0.5], [1]]);
  });

  it("compresses a CSV file that is too large to send as it is", async () => {
    const big = new File(["a,b\n" + "1,2\n".repeat(1000)], "big.csv", { type: "text/csv" });
    Sender.answers = false;
    const outcome = sendFile(big, "p1", new AbortController().signal, vi.fn(), 200);
    const xhr = await vi.waitFor(() => (Sender.last?.body ? Sender.last : Promise.reject()));
    const sent = xhr.body as File;
    expect(JSON.parse(site.mock.calls[0][1].body).size_bytes).toBe(sent.size);
    expect(sent.size).toBeLessThan(200);
    const back = sent.stream().pipeThrough(new DecompressionStream("gzip"));
    expect(await new Response(back).text()).toBe(await big.text());
    xhr.finish(200);
    expect(await outcome).toHaveProperty("dataset");

    // Still too large when compressed: nothing is asked of the server.
    site.mockClear();
    const refused = await sendFile(big, "p1", new AbortController().signal, vi.fn(), 10);
    expect([refused, asked()]).toEqual([{ problem: "fileTooLarge" }, []]);
  });

  it("says why a file was refused, before or after it was sent", async () => {
    site.mockResolvedValueOnce(refusal(409, "quota_exceeded"));
    const before = await sendFile(file, "p1", new AbortController().signal, vi.fn());
    expect([before, asked()]).toEqual([{ problem: "quotaExceeded" }, [start]]);

    site.mockClear();
    site.mockResolvedValueOnce(Response.json(address, { status: 201 }));
    site.mockResolvedValueOnce(refusal(422, "malformed_csv"));
    const after = await sendFile(file, "p1", new AbortController().signal, vi.fn());
    expect([after, asked()]).toEqual([{ problem: "malformedCsv" }, [start, finish, giveUp]]);
  });

  it("sends the file once more when the connection was cut", async () => {
    vi.useFakeTimers();
    Sender.answers = false;
    // Nothing arrived; or all of it did, and the answer was lost.
    for (const [status, text] of [[200, ""], [400, '{"code":"KeyAlreadyExists"}']] as const) {
      site.mockClear();
      Sender.last = null;
      const outcome = sendFile(file, "p1", new AbortController().signal, vi.fn());
      (await sender()).onerror();
      (await next()).finish(status, text);
      expect(await outcome).toEqual({ dataset: { id: "d1", name: "Savdo 2026" } });
      expect(asked()).toEqual([start, finish]);
    }
  });

  it("stops waiting for the connection when asked to", async () => {
    Sender.answers = false;
    const stop = new AbortController();
    const outcome = sendFile(file, "p1", stop.signal, vi.fn());
    (await sender()).onerror();
    stop.abort();
    expect(await outcome).toEqual({ problem: "cancelled" });
    expect(asked()).toEqual([start, giveUp]);
  });

  it("gives the upload up when the storage refuses it or the network stays away", async () => {
    vi.useFakeTimers();
    Sender.answers = false;
    const refused = sendFile(file, "p1", new AbortController().signal, vi.fn());
    (await sender()).finish(400, '{"code":"KeyAlreadyExists"}'); // at the first try it is no answer of ours
    expect(await refused).toEqual({ problem: "unavailable" });
    expect(asked()).toEqual([start, giveUp]);

    site.mockClear();
    Sender.last = null;
    const cut = sendFile(file, "p1", new AbortController().signal, vi.fn());
    (await sender()).onerror();
    for (let tried = 0; tried < 3; tried += 1) (await next()).onerror();
    expect(await cut).toEqual({ problem: "unavailable" });
    expect(asked()).toEqual([start, giveUp]);

    site.mockRejectedValue(new TypeError("offline"));
    const offline = await sendFile(file, "p1", new AbortController().signal, vi.fn());
    expect(offline).toEqual({ problem: "unavailable" });
  });

  it("stops when asked to, even before the address is known", async () => {
    Sender.answers = false;
    const stop = new AbortController();
    const outcome = sendFile(file, "p1", stop.signal, vi.fn());
    await sender();
    stop.abort();
    expect(await outcome).toEqual({ problem: "cancelled" });
    expect(asked()).toEqual([start, giveUp]);

    site.mockClear();
    expect(await sendFile(file, "p1", AbortSignal.abort(), vi.fn())).toEqual({
      problem: "cancelled",
    });
    expect(asked()).toEqual([start, giveUp]);
  });
});
