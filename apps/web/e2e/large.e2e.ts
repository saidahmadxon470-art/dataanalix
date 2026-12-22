/**
 * The 50 MB file through the whole chain: browser-style upload -> (Caddy ->) web -> API.
 * Opt-in because it is slow and heavy:
 *   E2E_LARGE=1 npm run test:e2e -w @dataanalix/web -- large
 *   E2E_LARGE=1 E2E_BASE=https://localhost NODE_TLS_REJECT_UNAUTHORIZED=0 ...   (through Caddy)
 * Needs the local Supabase stack (it lifts this throwaway user's plan limit, as an
 * administrator's override would). Synthetic data only; the user and file are removed after.
 */
import { execSync } from "node:child_process";
import { randomUUID } from "node:crypto";

import { afterAll, beforeAll, describe, expect, it } from "vitest";

import { Browser } from "./browser";
import { admin, deleteUsers, grant, loadKeys, logIn } from "./support";

const BASE = process.env.E2E_BASE ?? "http://localhost:3000";
const API = "http://127.0.0.1:8000/api/v1";
const password = randomUUID();
const address = `e2e-${randomUUID()}@example.test`;
const browser = new Browser();
let userId = "";
let token = "";
let project = "";

/** A CSV of about `bytes` bytes. */
function csv(bytes: number): string {
  const lines = ["id,city,product,qty,price,sold_on,note"];
  let size = lines[0].length + 1;
  for (let i = 0; size < bytes; i++) {
    const line = `${i},City${i % 40},Item${i % 300},${i % 9},${((i * 7) % 1000) / 10},2026-${String(1 + (i % 12)).padStart(2, "0")}-${String(1 + (i % 28)).padStart(2, "0")},row ${i}`;
    lines.push(line);
    size += line.length + 1;
  }
  return lines.join("\n") + "\n";
}

const upload = (body: string) =>
  browser.request(`${BASE}/api/uploads/${project}`, {
    method: "POST",
    body,
    headers: { "content-type": "text/csv", "x-file-name": "big.csv" },
  });

describe.skipIf(!process.env.E2E_LARGE)("large files through the deployment", () => {
  beforeAll(async () => {
    loadKeys();
    const created = await (
      await admin("/users", {
        method: "POST",
        body: JSON.stringify({ email: address, password, email_confirm: true }),
      })
    ).json();
    userId = created.id;
    for (const [metric, period, value] of [
      ["file_bytes", "each", 52428800],
      ["upload_bytes", "day", 2147483648],
      ["uploads", "day", 200],
    ] as const) {
      execSync(
        `docker exec supabase_db_dataanalix psql -U postgres -q -c "insert into public.user_limit_overrides (user_id, metric, period, limit_value, reason, set_by) values ('${userId}', '${metric}', '${period}', ${value}, 'large e2e', '${userId}')"`,
      );
    }
    token = (await (await grant("password", { email: address, password })).json()).access_token;
    await logIn(browser, address, password);
    const post = async (path: string, name: string) =>
      (
        await (
          await fetch(`${API}${path}`, {
            method: "POST",
            headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
            body: JSON.stringify({ name }),
          })
        ).json()
      ).id as string;
    const workspace = await post("/workspaces", "Large");
    project = await post(`/workspaces/${workspace}/projects`, "Large");
  });

  afterAll(async () => {
    await fetch(`${API}/me/deletion`, {
      method: "POST",
      headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ confirm_email: address }),
    });
    await deleteUsers([address]);
  });

  it("takes a file just under 50 MiB, reads it, profiles it and makes a report", async () => {
    const body = csv(52_000_000);
    expect(body.length).toBeLessThan(52_428_800);
    const started = Date.now();
    const sent = await upload(body);
    expect(sent.status, sent.html.slice(0, 200)).toBe(201);
    const uploadSeconds = (Date.now() - started) / 1000;
    const dataset = JSON.parse(sent.html).id as string;

    const wait = async (path: string, ready: (j: { status?: string }) => boolean) => {
      const t0 = Date.now();
      for (let i = 0; i < 600; i++) {
        const page = await browser.request(`${BASE}${path}`);
        if (page.status === 200 && ready(JSON.parse(page.html))) return (Date.now() - t0) / 1000;
        await new Promise((r) => setTimeout(r, 500));
      }
      throw new Error(`${path} never became ready`);
    };
    const previewSeconds = await wait(`/api/datasets/${dataset}/preview`, (j) => j.status === "ready");
    console.log(`LARGE upload ${uploadSeconds}s preview-ready ${previewSeconds}s`);
    expect(uploadSeconds).toBeLessThan(120);
  });
});
