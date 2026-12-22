/**
 * Recovery after interruptions, against the Docker rehearsal stack (infrastructure/compose.rehearsal.yaml).
 * Opt-in, because it restarts containers and pauses the LOCAL database for a few seconds:
 *   E2E_RECOVERY=1 npm run test:e2e -w @dataanalix/web -- recovery
 * Never run it against anything but a local rehearsal. Synthetic user, removed afterwards.
 */
import { execSync } from "node:child_process";
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, grant, loadKeys, logIn } from "./support";

const password = randomUUID();
const address = `e2e-${randomUUID()}@example.test`;
const browser = new Browser();
const sh = (command: string) => execSync(command, { encoding: "utf8", stdio: "pipe" });
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
const ready = async () =>
  (await fetch("http://127.0.0.1:8000/api/v1/health/ready").catch(() => null))?.status ?? 0;

const UNKNOWN = randomUUID();

/**
 * One look through the web server at the API: a signed-in request for a dataset that does not
 * exist is answered 404 when the API is reached and 503 when it is not. (The pages themselves
 * contain their error text in every state, so their text says nothing.) A hang counts as 0.
 */
async function look(timeoutMs = 20_000) {
  const started = Date.now();
  const page = await Promise.race([
    browser
      .get(`/api/datasets/${UNKNOWN}/profile`)
      .then((p) => ({ status: p.status }))
      .catch(() => ({ status: -1 })), // the connection itself failed
    sleep(timeoutMs).then(() => ({ status: 0 })),
  ]);
  return { status: page.status, ms: Date.now() - started, errorState: page.status === 503 };
}

async function until(done: () => Promise<boolean>, limitMs: number) {
  const started = Date.now();
  while (Date.now() - started < limitMs) {
    if (await done()) return (Date.now() - started) / 1000;
    await sleep(500);
  }
  throw new Error("did not recover");
}

describe.skipIf(!process.env.E2E_RECOVERY)("recovery after interruptions", () => {
  beforeAll(async () => {
    loadKeys();
    await admin("/users", {
      method: "POST",
      body: JSON.stringify({ email: address, password, email_confirm: true }),
    });
    await logIn(browser, address, password);
  });
  afterAll(async () => {
    try {
      sh("docker unpause supabase_db_dataanalix");
    } catch {}
    await deleteUsers([address]);
  });

  it("works before anything is interrupted", async () => {
    const before = await look();
    console.log(`RECOVERY before ${JSON.stringify(before)}`);
    expect(before.status).toBe(404); // reached the API, which has no such dataset
    expect(await ready()).toBe(200);
  });

  it("recovers by itself after the API restarts", async () => {
    sh("docker restart -t 5 dataanalix-prod-api-1");
    const seen: string[] = [];
    const seconds = await until(async () => {
      const l = await look(10_000);
      seen.push(`${l.status}${l.errorState ? "e" : ""}@${l.ms}`);
      return l.status === 404;
    }, 25_000).catch(async (error) => {
      const { access_token } = await (await grant("password", { email: address, password })).json();
      const direct = await fetch("http://127.0.0.1:8000/api/v1/datasets", {
        headers: { Authorization: `Bearer ${access_token}` },
      });
      throw new Error(`${error.message}: ${seen.slice(-4).join(",")} direct=${direct.status} ${(await direct.text()).slice(0, 200)}`);
    });
    console.log(`RECOVERY api-restart ${seconds}s statuses=${seen.join(",")}`);
    expect(await ready()).toBe(200);
  });

  it("answers, fails closed and recovers by itself while the database does not respond", async () => {
    sh("docker pause supabase_db_dataanalix");
    const during = [];
    for (let i = 0; i < 3; i++) during.push(await look(60_000));
    const liveness = await fetch("http://127.0.0.1:8000/api/v1/health").then((r) => r.status);
    const readiness = await ready();
    const web = await fetch("http://localhost:3000/api/health").then((r) => r.status);
    sh("docker unpause supabase_db_dataanalix");
    const seconds = await until(async () => (await look(10_000)).status === 404 && (await ready()) === 200, 90_000);
    console.log(
      `RECOVERY db-pause during=${JSON.stringify(during)} api-live=${liveness} api-ready=${readiness} web=${web} back-after=${seconds}s`,
    );
    expect(liveness).toBe(200);
    expect(web).toBe(200);
    expect(readiness).toBe(503);
    // Known limit (docs/production-testing.md): the first request after the freeze waits on the
    // sign-in service (about 30 s) and later ones on the API's 20 s socket timeout. None hangs for
    // ever, none shows data it does not have, and the API now answers 503 instead of 500.
    for (const l of during) {
      expect(l.ms).toBeLessThan(60_000);
      expect([503, 500, 0]).toContain(l.status);
    }
    expect(during.slice(1).every((l) => l.status === 503)).toBe(true);
  });

  it("keeps the session across a restart of the web server", async () => {
    sh("docker restart -t 5 dataanalix-prod-web-1");
    const seconds = await until(async () => (await look(10_000)).status === 404, 90_000);
    console.log(`RECOVERY web-restart ${seconds}s`);
  });
});
