import { useFormatter, useTranslations } from "next-intl";

import { Badge, type Tone } from "@/components/badge";
import { Card } from "@/components/card";
import { fileSize } from "@/lib/format";
import type { UsageLimit } from "@dataanalix/shared-types";

/** How full a limit is. Text says it too, so colour is never the only signal. */
export function fill(used: number | null, limit: number | null): number | null {
  if (used === null || limit === null) return null;
  if (limit === 0) return 100;
  return Math.min(100, Math.round((used / limit) * 100));
}

export function toneOf(used: number | null, limit: number | null): Tone {
  const percent = fill(used, limit);
  if (percent === null) return "neutral";
  return percent >= 100 ? "bad" : percent >= 80 ? "wait" : "good";
}

const DASH = " — ";
const BAR: Record<Tone, string> = {
  neutral: "bg-line",
  brand: "bg-brand-500",
  good: "bg-brand-500",
  wait: "bg-amber-500",
  bad: "bg-red-600",
};

/** A number of the unit a limit is counted in (bytes become KB or MB). */
export function useAmount() {
  const format = useFormatter();
  return (value: number, unit: string) =>
    unit === "bytes" ? fileSize(format, value) : format.number(value);
}

/** The reset moment, always in UTC so it means the same wherever you are. */
export function useReset() {
  const format = useFormatter();
  return (iso: string) =>
    format.dateTime(new Date(iso), {
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
      timeZone: "UTC",
    });
}

/** One period of one limit: how much is used, how much is left and when it resets. */
export function LimitRow({ item }: { item: UsageLimit }) {
  const t = useTranslations("usage");
  const amount = useAmount();
  const reset = useReset();
  const label = t(`periods.${item.period}`);
  if (item.kind === "each") {
    return (
      <p className="text-sm">
        <span className="text-muted">{label}: </span>
        <span className="font-medium">
          {item.limit === null ? t("noLimit") : t("upTo", { size: amount(item.limit, item.unit) })}
        </span>
      </p>
    );
  }
  const used = item.used ?? 0;
  const percent = fill(used, item.limit);
  const tone = toneOf(used, item.limit);
  return (
    <div className="flex flex-col gap-1.5" data-limit={`${item.metric}:${item.period}`}>
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1 text-sm">
        <span className="text-muted">{label}</span>
        <span className="font-medium">
          {item.limit === null
            ? t("usedNoLimit", { used: amount(used, item.unit) })
            : t("usedOf", { used: amount(used, item.unit), limit: amount(item.limit, item.unit) })}
        </span>
      </div>
      {percent !== null && (
        <div
          role="progressbar"
          aria-label={`${t(`metrics.${item.metric}.title`)} · ${label}`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={percent}
          aria-valuetext={t("percentUsed", { percent })}
          className="h-2 overflow-hidden rounded-full bg-canvas"
        >
          <div className={`h-full rounded-full ${BAR[tone]}`} style={{ width: `${percent}%` }} />
        </div>
      )}
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
        {item.remaining !== null && (
          <span>{t("left", { left: amount(item.remaining, item.unit) })}</span>
        )}
        {item.resets_at && <span>{t("resets", { date: reset(item.resets_at) })}</span>}
        {tone === "bad" && <Badge tone="bad">{t("reachedBadge")}</Badge>}
        {tone === "wait" && <Badge tone="wait">{t("almostBadge")}</Badge>}
        {item.source === "override" && <Badge tone="brand">{t("custom")}</Badge>}
      </div>
    </div>
  );
}

/** One thing that is limited, with each of its periods. */
export function MetricCard({ metric, items }: { metric: UsageLimit["metric"]; items: UsageLimit[] }) {
  const t = useTranslations("usage");
  return (
    <Card className="flex flex-col gap-3">
      <div>
        <h3 className="text-sm font-semibold">{t(`metrics.${metric}.title`)}</h3>
        <p className="mt-0.5 text-xs text-muted">{t(`metrics.${metric}.hint`)}</p>
      </div>
      {items.map((item) => (
        <LimitRow key={item.period} item={item} />
      ))}
    </Card>
  );
}

/** What stopped, in words: which limit, what to do and when it comes back. */
export function ReachedList({ items }: { items: UsageLimit[] }) {
  const t = useTranslations("usage");
  const amount = useAmount();
  const reset = useReset();
  return (
    <ul className="mt-2 list-disc space-y-1 pl-5 text-sm">
      {items.map((item) => (
        <li key={`${item.metric}:${item.period}`}>
          <strong>{t(`metrics.${item.metric}.title`)}</strong>
          {DASH}
          {item.resets_at
            ? t("reachedUntil", {
                limit: amount(item.limit ?? 0, item.unit),
                period: t(`periodsInline.${item.period}`),
                date: reset(item.resets_at),
              })
            : t("reachedTotal", { limit: amount(item.limit ?? 0, item.unit) })}
        </li>
      ))}
    </ul>
  );
}
