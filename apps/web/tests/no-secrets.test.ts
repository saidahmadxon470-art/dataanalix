import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

import { describe, expect, it } from "vitest";

const walk = (dir: string): string[] =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });

describe("web code and secrets", () => {
  it("never reads a provider key or names one in code", () => {
    const root = join(process.cwd(), "src");
    for (const file of walk(root).filter((f) => /\.(ts|tsx)$/.test(f))) {
      const text = readFileSync(file, "utf8");
      expect(text, file).not.toMatch(/(OPENAI|ANTHROPIC|OPEN_MODEL)_API_KEY|EXAM_GOOGLE_KEY/);
      expect(text, file).not.toMatch(/sk-[A-Za-z0-9_-]{16,}/);
    }
  });
});
