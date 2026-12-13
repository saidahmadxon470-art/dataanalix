import { connection } from "next/server";
import { Suspense } from "react";

import { ApiStatus } from "@/components/api-status";
import { getApiHealth } from "@/lib/api-health";

async function LiveApiStatus() {
  await connection(); // check on every request, never at build time
  return <ApiStatus health={await getApiHealth()} />;
}

export default function Home() {
  return (
    <main className="mx-auto flex max-w-2xl flex-col gap-6 px-6 py-24">
      <h1 className="text-3xl font-semibold tracking-tight">DATAANALIX</h1>
      <p className="text-zinc-600 dark:text-zinc-400">
        Project foundation is in place. Analytics features arrive in later phases.
      </p>
      <Suspense fallback={<p role="status">Checking API…</p>}>
        <LiveApiStatus />
      </Suspense>
    </main>
  );
}
