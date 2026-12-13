// Writes the local Supabase address and publishable key where the web app and Docker read
// them. The publishable key is meant to be public; no Supabase secret key is written anywhere.
import { execSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const output = execSync("npx supabase status -o json", { cwd: root, encoding: "utf8" });
const status = JSON.parse(output.slice(output.indexOf("{")));
const key = status.PUBLISHABLE_KEY;

function upsert(file, values) {
  let lines = existsSync(file) ? readFileSync(file, "utf8").split(/\r?\n/) : [];
  for (const [name, value] of Object.entries(values)) {
    const index = lines.findIndex((line) => line.startsWith(`${name}=`));
    if (index >= 0) lines[index] = `${name}=${value}`;
    else lines.push(`${name}=${value}`);
  }
  writeFileSync(file, lines.join("\n").replace(/\n*$/, "\n"));
  console.log(`Updated ${file}`);
}

const env = join(root, ".env");
const webEnv = join(root, "apps/web/.env.local");
// Kept if one exists already, so running this again does not invalidate anything.
const read = (file) => (existsSync(file) ? readFileSync(file, "utf8") : "");
const secret =
  /^AUTH_COOKIE_SECRET=(.{32,})$/m.exec(read(webEnv))?.[1].trim() ??
  randomBytes(32).toString("base64url");
if (!existsSync(env)) copyFileSync(join(root, ".env.example"), env);
upsert(env, { SUPABASE_PUBLISHABLE_KEY: key, AUTH_COOKIE_SECRET: secret });
upsert(webEnv, {
  SUPABASE_URL: status.API_URL,
  SUPABASE_PUBLISHABLE_KEY: key,
  API_URL: "http://127.0.0.1:8000",
  AUTH_COOKIE_SECRET: secret,
});
