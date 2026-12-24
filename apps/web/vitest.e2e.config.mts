import { defineConfig } from "vitest/config";

// Needs the local Supabase stack, the API on :8000 and the web app on :3000.
export default defineConfig({
  test: {
    environment: "node",
    include: ["e2e/**/*.e2e.ts"],
    fileParallelism: false, // one local stack, and beta.e2e.ts changes a setting of all of it
    testTimeout: 180_000,
    hookTimeout: 180_000,
  },
});
