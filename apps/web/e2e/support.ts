import { execSync } from "node:child_process";
import { fileURLToPath } from "node:url";

import { expect } from "vitest";

import { APP, Browser } from "./browser";

export const SUPABASE = "http://127.0.0.1:55321";
export const MAIL = "http://127.0.0.1:55324/api/v1";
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

export const grant = (type: string, body: object) =>
  fetch(`${SUPABASE}/auth/v1/token?grant_type=${type}`, {
    method: "POST",
    headers: { apikey: keys.PUBLISHABLE_KEY, "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

export async function deleteUsers(addresses: string[]) {
  const { users } = await (await admin("/users?per_page=1000")).json();
  for (const user of users) {
    if (addresses.includes(user.email)) await admin(`/users/${user.id}`, { method: "DELETE" });
  }
}

/** The newest email to `to` that carries a confirmation link of this type. */
export async function email(to: string, type: "email" | "recovery") {
  for (let attempt = 0; attempt < 40; attempt++) {
    const search = await (await fetch(`${MAIL}/search?query=to:${to}`)).json();
    for (const { ID, Subject } of search.messages) {
      const { HTML } = await (await fetch(`${MAIL}/message/${ID}`)).json();
      const link = /href="([^"]*auth\/confirm[^"]*)"/.exec(HTML)?.[1]?.replace(/&amp;/g, "&");
      if (link?.endsWith(`type=${type}`)) {
        expect(link.startsWith(APP)).toBe(true);
        return { subject: String(Subject), html: String(HTML), link: link.slice(APP.length) };
      }
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`No ${type} email for the test address`);
}

export const emailedLink = async (to: string, type: "email" | "recovery") =>
  (await email(to, type)).link;

export const logIn = (browser: Browser, address: string, secret: string, next = "/dashboard") =>
  browser.submit(`/login?next=${encodeURIComponent(next)}`, 'name="password"', {
    email: address,
    password: secret,
  });
