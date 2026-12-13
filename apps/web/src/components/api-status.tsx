import type { ApiHealth } from "@/lib/api-health";

export function ApiStatus({ health }: { health: ApiHealth }) {
  return (
    <p role="status" className="flex items-center gap-2">
      <span
        aria-hidden
        className={`size-2.5 rounded-full ${health.reachable ? "bg-emerald-500" : "bg-red-500"}`}
      />
      {health.reachable ? `API online (version ${health.version})` : `API offline: ${health.reason}`}
    </p>
  );
}
