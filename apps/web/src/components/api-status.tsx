import { useTranslations } from "next-intl";

import type { ApiHealth } from "@/lib/api-health";

const dot = (health: ApiHealth | null) =>
  !health ? "bg-amber-500" : health.reachable ? "bg-emerald-500" : "bg-red-500";

/** `health` is null until the API has answered. */
export function ApiStatus({ health }: { health: ApiHealth | null }) {
  const t = useTranslations("apiStatus");
  return (
    <p role="status" className="flex items-center gap-2">
      <span aria-hidden className={`size-2.5 rounded-full ${dot(health)}`} />
      {!health
        ? t("checking")
        : health.reachable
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
