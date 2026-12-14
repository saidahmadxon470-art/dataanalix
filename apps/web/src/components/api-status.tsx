import { useTranslations } from "next-intl";

import type { ApiHealth } from "@/lib/api-health";

export function ApiStatus({ health }: { health: ApiHealth }) {
  const t = useTranslations("apiStatus");
  return (
    <p role="status" className="flex items-center gap-2">
      <span
        aria-hidden
        className={`size-2.5 rounded-full ${health.reachable ? "bg-emerald-500" : "bg-red-500"}`}
      />
      {health.reachable
        ? t("online", { version: health.version })
        : t("offline", {
            reason:
              health.reason === "http"
                ? t("reason.http", { status: String(health.status) })
                : t(`reason.${health.reason}`),
          })}
    </p>
  );
}
