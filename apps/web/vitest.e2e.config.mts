import { defineConfig } from "vitest/config";

// Needs the local Supabase stack, the API on :8000 and the web app on :3000.
export default defineConfig({
  test: {
    environment: "node",
    include: ["e2e/**/*.e2e.ts"],
    fileParallelism: false, // the files share one mailbox
    testTimeout: 180_000,
    hookTimeout: 180_000,
  },
});
