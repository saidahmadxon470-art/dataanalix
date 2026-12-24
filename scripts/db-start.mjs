// Starts local Supabase with the Google keys from .env and says which ways of signing in are
// ready (docs/auth.md). No value is printed. Safe to run again at any time.
import { execSync, spawnSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { parseEnv } from "node:util";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const file = join(root, ".env");
const {
  GOOGLE_CLIENT_ID: googleId,
  GOOGLE_CLIENT_SECRET: googleSecret,
  TELEGRAM_BOT_TOKEN: botToken,
} = { ...(existsSync(file) ? parseEnv(readFileSync(file, "utf8")) : {}), ...process.env };
const google = Boolean(googleId && googleSecret);

const started = spawnSync(
  "npx supabase start -x realtime,imgproxy,postgres-meta,studio,edge-runtime,logflare,vector,supavisor",
  {
    cwd: root,
    shell: true,
    stdio: "inherit",
    // The Supabase CLI reads SUPABASE_<setting> in place of the value in config.jsonc.
    env: google
      ? {
          ...process.env,
          SUPABASE_AUTH_EXTERNAL_GOOGLE_ENABLED: "true",
          SUPABASE_AUTH_EXTERNAL_GOOGLE_CLIENT_ID: googleId,
          SUPABASE_AUTH_EXTERNAL_GOOGLE_SECRET: googleSecret,
        }
      : process.env,
  },
);
if (started.status !== 0) process.exit(started.status ?? 1);

const output = execSync("npx supabase status -o json", { cwd: root, encoding: "utf8" });
const auth = `${JSON.parse(output.slice(output.indexOf("{"))).API_URL}/auth/v1`;

/** Asks the running stack, so that settings changed after it started are noticed. */
async function clientOf(provider) {
  const answer = await fetch(`${auth}/authorize?provider=${provider}`, { redirect: "manual" });
  const address = answer.headers.get("location");
  return address && new URL(address).searchParams.get("client_id");
}
const state = async (filled, missing, provider, id) => {
  if (!filled) return `not set up: fill in ${missing} in .env`;
  const ready = (await clientOf(provider)) === id;
  return ready ? "ready" : "restart needed: npm run db:stop, then npm run db:start";
};

console.log(`
Signing in (docs/auth.md)
  Google    ${await state(google, "GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET", "google", googleId)}
  Telegram  ${await state(botToken, "TELEGRAM_BOT_TOKEN", "keycloak", "dataanalix")}
  Redirect address to register with Google: ${auth}/callback`);
