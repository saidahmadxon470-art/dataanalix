// Production smoke test: read-only checks of a running deployment, safe against production.
// It signs in as nobody, creates nothing and sends no secret. Usage:
//   node scripts/smoke-test.mjs https://app.example.com
//   node scripts/smoke-test.mjs https://localhost --insecure     (a local Caddy certificate)
// Exit code 0 when every check passes.
const args = process.argv.slice(2);
const base = (args.find((a) => !a.startsWith("--")) ?? "").replace(/\/$/, "");
const insecure = args.includes("--insecure");
if (!base) {
  console.error("usage: node scripts/smoke-test.mjs <https://address> [--insecure]");
  process.exit(2);
}
if (insecure) process.env.NODE_TLS_REJECT_UNAUTHORIZED = "0";

const results = [];
async function check(name, fn) {
  try {
    const detail = await fn();
    results.push({ name, ok: true, detail });
  } catch (error) {
    results.push({ name, ok: false, detail: error.message });
  }
}
const get = (path, init = {}) => fetch(base + path, { redirect: "manual", ...init });
function expect(condition, message) {
  if (!condition) throw new Error(message);
}

await check("web liveness answers", async () => {
  const response = await get("/api/health");
  expect(response.status === 200, `status ${response.status}`);
  const body = await response.json();
  expect(body.service === "dataanalix-web", "wrong service");
});

await check("the home page is public and renders", async () => {
  const response = await get("/");
  expect(response.status === 200, `status ${response.status}`);
  expect(!/Internal Server Error|Application error/i.test(await response.text()), "error page");
});

await check("the login page renders in a browser-safe way", async () => {
  const response = await get("/login");
  expect(response.status === 200, `status ${response.status}`);
  const html = await response.text();
  for (const way of ["google", "telegram"]) {
    expect(html.includes(`href="/auth/${way}?`), `no ${way} button on the login page`);
  }
  expect(!/Internal Server Error|Application error/i.test(html), "error page");
});

// A rehearsal with a local certificate has no real Google or Telegram settings.
if (!insecure) {
  await check("signing in with google is set up", async () => {
    const address = (await get("/auth/google")).headers.get("location") ?? "";
    expect(address.startsWith("https://accounts.google.com/"), "it does not lead there: see docs/deployment.md");
  });

  await check("signing in with a telegram code is set up", async () => {
    const response = await get("/auth/telegram");
    const address = response.headers.get("location") ?? "";
    expect(address.includes("/login/telegram"), "Supabase does not know it: see docs/deployment.md");
    const cookie = response.headers.getSetCookie().map((c) => c.split(";")[0]).join("; ");
    const page = await get(new URL(address, base).pathname, { headers: { cookie } });
    expect(page.status === 200, "the bot does not answer: see docs/deployment.md");
    expect(/href="https:\/\/t\.me\/\w+\?start=/.test(await page.text()), "no link to the bot");
  });
}

await check("security headers are present", async () => {
  const headers = (await get("/login")).headers;
  const csp = headers.get("content-security-policy") ?? "";
  expect(/script-src[^;]*'nonce-/.test(csp), "CSP has no nonce");
  expect(!/unsafe-eval/.test(csp), "CSP allows unsafe-eval");
  expect(/frame-ancestors 'none'/.test(csp), "CSP allows framing");
  expect(headers.get("x-frame-options") === "DENY", "X-Frame-Options");
  expect(headers.get("x-content-type-options") === "nosniff", "nosniff");
  expect(!headers.get("x-powered-by"), "X-Powered-By is sent");
  if (base.startsWith("https://")) {
    expect(/max-age=\d+/.test(headers.get("strict-transport-security") ?? ""), "no HSTS");
  }
});

await check("a request from another site cannot upload", async () => {
  const response = await get("/api/uploads/00000000-0000-0000-0000-000000000000", {
    method: "POST",
    headers: { "sec-fetch-site": "cross-site" },
    body: '{"filename": "a.csv", "size_bytes": 8}',
  });
  expect(response.status === 403, `status ${response.status}`);
});

await check("an upload without a session is refused", async () => {
  const response = await get("/api/uploads/00000000-0000-0000-0000-000000000000", {
    method: "POST",
    headers: { "sec-fetch-site": "same-origin" },
    body: '{"filename": "a.csv", "size_bytes": 8}',
  });
  expect(response.status === 401, `status ${response.status}`);
});

await check("a private page needs a session", async () => {
  const response = await get("/datasets");
  expect([302, 303, 307, 308].includes(response.status), `status ${response.status}`);
});

if (base.startsWith("https://")) {
  await check("plain http is sent to https", async () => {
    const url = new URL(base);
    const response = await fetch(`http://${url.host.replace(/:443$/, "")}/login`, { redirect: "manual" });
    expect([301, 302, 307, 308].includes(response.status), `status ${response.status}`);
    expect((response.headers.get("location") ?? "").startsWith("https://"), "not an https redirect");
  });
}

await check("the API's own address is not served here", async () => {
  const response = await get("/api/v1/health");
  // The web app has no such route: it must not pass the API through.
  expect(response.status === 404, `status ${response.status}`);
});

let failed = 0;
for (const { name, ok, detail } of results) {
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok ? "" : `: ${detail}`}`);
  if (!ok) failed += 1;
}
console.log(`\n${results.length - failed} of ${results.length} checks passed`);
process.exit(failed ? 1 : 0);
