// Regenerates packages/shared-types from the FastAPI application.
import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const venvPython = join(
  root,
  "services/api/.venv",
  process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);

if (!existsSync(venvPython)) {
  console.error("Python environment not found. Create services/api/.venv first (see README).");
  process.exit(1);
}

const run = (command, args) => execFileSync(command, args, { cwd: root, stdio: "inherit" });
const require = createRequire(join(root, "packages/shared-types/package.json"));
const cli = join(dirname(require.resolve("openapi-typescript/package.json")), "bin/cli.js");

run(venvPython, ["services/api/scripts/export_openapi.py"]);
run(process.execPath, [
  cli,
  "packages/shared-types/openapi.json",
  "-o",
  "packages/shared-types/src/api.d.ts",
]);
