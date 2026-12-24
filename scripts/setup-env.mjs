// Writes the local Supabase address and publishable key where the web app and Docker read
// them. The publishable key is meant to be public; no Supabase secret key is written anywhere.
import { execSync } from "node:child_process";
import { copyFileSync, existsSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseEnv } from "node:util";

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
if (!existsSync(env)) copyFileSync(join(root, ".env.example"), env);
// Lines about signing in, for a .env made before Google and Telegram.
const saved = parseEnv(readFileSync(env, "utf8"));
const missing = Object.entries(parseEnv(readFileSync(join(root, ".env.example"), "utf8"))).filter(
  ([name]) => /^(GOOGLE|TELEGRAM)_/.test(name) && !(name in saved),
);
upsert(env, { SUPABASE_PUBLISHABLE_KEY: key, ...Object.fromEntries(missing) });
upsert(join(root, "apps/web/.env.local"), {
  SUPABASE_URL: status.API_URL,
  SUPABASE_PUBLISHABLE_KEY: key,
  API_URL: "http://127.0.0.1:8000",
});
