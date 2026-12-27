import type { Metadata } from "next";
import { getFormatter, getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { Card, PageHeader, Section } from "@/components/card";
import { ErrorState } from "@/components/states";
import { Fold } from "@/components/ui";
import { MetricCard, ReachedList } from "@/components/usage-view";
import { api } from "@/lib/api";
import { NOTHING } from "@/lib/format";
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
  const { plan, limits, ai } = usage.data;
  const reached = limits.filter(
    (l) => l.kind !== "each" && l.limit !== null && l.used !== null && l.used >= l.limit,
  );
  const money = (micros: number) =>
    format.number(micros / 1_000_000, {
      style: "currency",
      currency: ai.currency,
      minimumFractionDigits: 2,
      maximumFractionDigits: 4,
    });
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

      <Section title={t("usage.ai.title")}>
        <Card className="flex flex-col gap-4">
          <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label={t("usage.ai.requests")} value={format.number(ai.requests)} />
            <Stat label={t("usage.ai.failed")} value={format.number(ai.failed)} />
            <Stat
              label={t("usage.ai.tokens")}
              value={t("usage.ai.tokensValue", {
                input: format.number(ai.input_tokens),
                output: format.number(ai.output_tokens),
              })}
            />
            <Stat label={t("usage.ai.cost")} value={`≈ ${money(ai.cost_micros)}`} />
          </dl>
          <p className="text-sm text-muted">{t("usage.ai.costNote")}</p>
          {ai.cost_unknown > 0 && (
            <p className="text-sm text-muted">
              {t("usage.ai.unknown", { count: ai.cost_unknown })}
            </p>
          )}
          {ai.without_usage > 0 && (
            <p className="text-sm text-muted">
              {t("usage.ai.withoutUsage", { count: ai.without_usage })}
            </p>
          )}
          {ai.models.length === 0 ? (
            <p className="text-sm text-muted">{t("usage.ai.empty")}</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-96 text-left text-sm">
                <caption className="sr-only">{t("usage.ai.byModel")}</caption>
                <thead className="text-muted">
                  <tr>
                    <th scope="col" className="py-1 pr-3 font-medium">
                      {t("usage.ai.model")}
                    </th>
                    <th scope="col" className="py-1 pr-3 text-right font-medium">
                      {t("usage.ai.requests")}
                    </th>
                    <th scope="col" className="py-1 pr-3 text-right font-medium">
                      {t("usage.ai.tokens")}
                    </th>
                    <th scope="col" className="py-1 text-right font-medium">
                      {t("usage.ai.cost")}
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {ai.models.map((m) => (
                    <tr key={`${m.provider}/${m.model}`} className="border-t border-line">
                      <td className="py-2 pr-3 break-all">
                        {m.model || m.provider || NOTHING}
                      </td>
                      <td className="figure py-2 pr-3 text-right">{format.number(m.requests)}</td>
                      <td className="figure py-2 pr-3 text-right">
                        {format.number(m.input_tokens + m.output_tokens)}
                      </td>
                      <td className="figure py-2 text-right">
                        {m.cost_micros > 0 ? `≈ ${money(m.cost_micros)}` : NOTHING}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </Section>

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

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="figure mt-0.5 text-lg font-semibold">{value}</dd>
    </div>
  );
}
