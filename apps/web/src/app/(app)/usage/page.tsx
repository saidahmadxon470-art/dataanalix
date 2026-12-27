import type { Metadata } from "next";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { Card, PageHeader, Section } from "@/components/card";
import { ErrorState } from "@/components/states";
import { Fold } from "@/components/ui";
import { MetricCard, ReachedList } from "@/components/usage-view";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import type { Usage, UsageLimit } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("usage"))("title") };
}

/** The metrics of one kind, in the order the server lists them, each with its periods. */
function grouped(limits: UsageLimit[], kind: UsageLimit["kind"]) {
  const metrics = new Map<UsageLimit["metric"], UsageLimit[]>();
  for (const item of limits.filter((l) => l.kind === kind)) {
    metrics.set(item.metric, [...(metrics.get(item.metric) ?? []), item]);
  }
  return [...metrics];
}

export default async function UsagePage() {
  await requireUser();
  const [t, format, usage] = await Promise.all([
    getTranslations(),
    getFormatter(),
    api<Usage>("/usage"),
  ]);

  if (!usage.ok) {
    return (
      <>
        <PageHeader title={t("usage.title")} description={t("usage.intro")} />
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      </>
    );
  }
  const { plan, limits } = usage.data;
  const reached = limits.filter(
    (l) => l.kind !== "each" && l.limit !== null && l.used !== null && l.used >= l.limit,
  );
  const planName = plan.id === "free_beta" ? t("usage.planFreeBeta") : plan.name;
  const sections = [
    ["window", "usage.windowTitle"],
    ["total", "usage.totalTitle"],
    ["each", "usage.eachTitle"],
  ] as const;

  return (
    <>
      <PageHeader
        title={t("usage.title")}
        description={t("usage.intro")}
        actions={<Badge tone="brand">{t("usage.plan", { name: planName })}</Badge>}
      />

      {reached.length > 0 && (
        <div
          role="status"
          className="rounded-card border border-red-200 bg-red-50 p-5 text-red-900"
          data-testid="limit-reached"
        >
          <h2 className="font-semibold">{t("usage.reachedTitle")}</h2>
          <p className="mt-1 text-sm">{t("usage.reachedBody")}</p>
          <ReachedList items={reached} />
        </div>
      )}

      {sections.map(([kind, title]) => {
        const metrics = grouped(limits, kind);
        if (metrics.length === 0) return null;
        return (
          <Section key={kind} title={t(title)}>
            <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
              {metrics.map(([metric, items]) => (
                <MetricCard key={metric} metric={metric} items={items} />
              ))}
            </div>
          </Section>
        );
      })}

      <Card>
        <Fold label={t("usage.how.title")}>
          <ul className="list-disc space-y-2 pl-5 text-sm text-muted">
            {(["started", "ai", "reset", "beta"] as const).map((key) => (
              <li key={key}>{t(`usage.how.${key}`)}</li>
            ))}
          </ul>
        </Fold>
      </Card>
    </>
  );
}
