import { execFileSync, execSync } from "node:child_process";
import { createHash, randomInt, randomUUID } from "node:crypto";
import { fileURLToPath } from "node:url";

import type { Browser, PageResult } from "./browser";

export const SUPABASE = "http://127.0.0.1:55321";
const root = fileURLToPath(new URL("../../../", import.meta.url));

export let keys: { PUBLISHABLE_KEY: string; SECRET_KEY: string };

export function loadKeys() {
  const output = execSync("npx supabase status -o json", { cwd: root, encoding: "utf8" });
  keys = JSON.parse(output.slice(output.indexOf("{")));
}

export const admin = (path: string, init: RequestInit = {}) =>
  fetch(`${SUPABASE}/auth/v1/admin${path}`, {
    ...init,
    headers: {
      apikey: keys.SECRET_KEY,
      Authorization: `Bearer ${keys.SECRET_KEY}`,
      "Content-Type": "application/json",
    },
  });

/** What an app could ask Supabase itself, with only the publishable key. */
export const auth = (path: string, body: object) =>
  fetch(`${SUPABASE}/auth/v1${path}`, {
    method: "POST",
    headers: { apikey: keys.PUBLISHABLE_KEY, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

/** A query as the owner of the local database. */
export const sql = (query: string) =>
  execFileSync(
    "docker",
    ["exec", "supabase_db_dataanalix", "psql", "-U", "postgres", "-tAc", query],
    { encoding: "utf8" },
  ).trim();

/** A test account whose owner first signed in with Google yesterday. Returns its id. */
export async function createUser(email: string, fromProvider: object = {}): Promise<string> {
  const response = await admin("/users", {
    method: "POST",
    body: JSON.stringify({ email, email_confirm: true, user_metadata: fromProvider }),
  });
  const { id } = await response.json();
  const google = '{"provider": "google", "providers": ["google"]}';
  sql(
    `update auth.users set created_at = now() - interval '1 day',
     raw_app_meta_data = '${google}' where id = '${id}'`,
  );
  return id;
}

/** The files of a test account. The admin's way of deleting an account leaves them behind. */
async function deleteFiles(owner: string) {
  for (const bucket of ["datasets", "reports", "avatars"]) {
    const names = sql(
      `select name from storage.objects where bucket_id = '${bucket}' and name like '${owner}/%'`,
    );
    if (!names) continue;
    await fetch(`${SUPABASE}/storage/v1/object/${bucket}`, {
      method: "DELETE",
      headers: {
        apikey: keys.SECRET_KEY,
        Authorization: `Bearer ${keys.SECRET_KEY}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ prefixes: names.split(/\r?\n/) }),
    });
  }
}

/** Test accounts, by email or id, with everything they stored. */
export async function deleteUsers(accounts: string[]) {
  const { users } = await (await admin("/users?per_page=1000")).json();
  for (const { id, email } of users) {
    if (accounts.includes(id) || accounts.includes(email)) {
      await deleteFiles(id);
      await admin(`/users/${id}`, { method: "DELETE" });
      sql(`delete from public.file_deletions where owner_id = '${id}'`);
    }
  }
}

/** A token for calling the API as a test account; only the secret key can make such a link. */
export async function accessToken(email: string): Promise<string> {
  const link = await admin("/generate_link", {
    method: "POST",
    body: JSON.stringify({ type: "magiclink", email }),
  });
  const { hashed_token } = await link.json();
  const session = await auth("/verify", { type: "magiclink", token_hash: hashed_token });
  return (await session.json()).access_token;
}

/**
 * Starts signing in and returns the address the visitor comes back to. The real Google cannot take
 * part in a test, so what Supabase stores once it has confirmed someone is written here.
 * Everything on our side is real: /auth/google, the one-time key it leaves in the browser, and the
 * exchange of the code for a session.
 */
export async function confirmed(browser: Browser, account: string, next = "/dashboard") {
  await browser.get(`/auth/google?next=${encodeURIComponent(next)}`);
  const cookie = browser.cookies.get("dataanalix-auth-code-verifier")!;
  const key = JSON.parse(Buffer.from(cookie.replace("base64-", ""), "base64url").toString());
  const challenge = createHash("sha256").update(key).digest("base64url");
  const code = randomUUID();
  sql(
    `insert into auth.flow_state (id, user_id, auth_code, code_challenge_method, code_challenge,
       provider_type, authentication_method, provider_access_token, provider_refresh_token,
       auth_code_issued_at, created_at, updated_at)
     select gen_random_uuid(), id, '${code}', 's256', '${challenge}', 'google', 'oauth', '', '',
       now(), now(), now() from auth.users where '${account}' in (id::text, email)`,
  );
  return `/auth/callback?code=${code}`;
}

/**
 * Uploads a file as the page does: asks the site where it goes, sends it straight to Supabase with
 * no cookie, and asks the site to check it. Returns the last answer: the dataset, or why not.
 */
export async function upload(
  browser: Browser,
  project: string,
  name: string,
  content: string,
  { headers = {}, site = "" }: { headers?: Record<string, string>; site?: string } = {},
): Promise<PageResult> {
  const size_bytes = Buffer.byteLength(content);
  const started = await browser.request(`${site}/api/uploads/${project}`, {
    method: "POST",
    body: JSON.stringify({ filename: name, size_bytes, content_type: "text/csv" }),
    headers: { "content-type": "application/json", ...headers },
  });
  if (started.status !== 201) return started;
  const { dataset_id, url, content_type } = JSON.parse(started.html);
  const type = { "content-type": content_type };
  const sent = await fetch(url, { method: "PUT", body: content, headers: type });
  if (!sent.ok) throw new Error(`Storage answered ${sent.status}: ${await sent.text()}`);
  return browser.request(`${site}/api/datasets/${dataset_id}/upload`, { method: "POST", headers });
}

/** Signs a test account in, by email or id. */
export const logIn = async (browser: Browser, account: string, next?: string) =>
  browser.get(await confirmed(browser, account, next));

// Signing in with a Telegram code needs nothing written for it: a small server stands in for
// Telegram (services/api/tests/fake_telegram_server.py), and the rest is real.
export type Person = { id: number; first_name: string; last_name?: string; username?: string };

/** Someone with a Telegram account that no other test uses. */
export const newPerson = (first_name: string, more: Partial<Person> = {}): Person => ({
  id: 7_000_000_000 + randomInt(1_000_000_000),
  first_name,
  ...more,
});

/** The ids of the accounts this person has here. */
export const accountsOf = ({ id }: Person) =>
  sql(`select user_id from auth.identities where provider = 'keycloak' and provider_id = '${id}'`)
    .split("\n")
    .filter(Boolean);

/** Fails with an explanation when the API talks to another bot, or to none. */
export async function needStandIn() {
  const answer = await fetch("http://127.0.0.1:8000/api/v1/auth/telegram/start", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ secret: "e".repeat(43), locale: "en" }),
  });
  if ((await answer.json()).bot !== "standin_bot") {
    throw new Error("Start the API with the stand-in for Telegram: see docs/testing.md");
  }
}

export const linkOn = (html: string) => /href="(https:\/\/t\.me\/[^"]+)"/.exec(html)?.[1] ?? "";

/** The person opens the bot's link and presses Start. Returns the bot's message. */
export async function press(link: string, from: Person): Promise<string> {
  const body = JSON.stringify({
    text: `/start ${new URL(link).searchParams.get("start")}`,
    from,
  });
  const answer = await fetch("http://127.0.0.1:9912/press", { method: "POST", body });
  return (await answer.json()).text;
}

/** From the button on the login page to the code in Telegram, and a way to type one. */
export async function askForCode(browser: Browser, person: Person, next = "/dashboard") {
  const { location } = await browser.get(`/auth/telegram?next=${encodeURIComponent(next)}`);
  const message = await press(linkOn((await browser.get(location!)).html), person);
  const code = /<code>(\d{6})<\/code>/.exec(message)![1];
  const type = (value: string) => browser.submit(location!, 'name="code"', { code: value });
  return { code, type };
}
