import type { Metadata } from "next";
import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { Badge } from "@/components/badge";
import { buttonClass } from "@/components/button";
import { Card, PageHeader } from "@/components/card";
import { DatasetCard } from "@/components/cards";
import { Icon, type IconName } from "@/components/icons";
import { LocalizedForm } from "@/components/localized-form";
import { EmptyState, ErrorState } from "@/components/states";
import { requireUser } from "@/lib/auth/session";
import { getDatasets } from "@/lib/data";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("analyst"))("title") };
}

/** The layout of the future analysis screen. Only choosing a dataset works today. */
export default async function AnalystPage({ searchParams }: PageProps<"/analyst">) {
  await requireUser();
  const [t, params, datasets] = await Promise.all([
    getTranslations(),
    searchParams,
    getDatasets(),
  ]);
  const items = datasets.ok ? datasets.data.items : [];
  // Only a dataset from the caller's own list can be shown, whatever the address says.
  const selected = items.find((d) => d.id === params.dataset);

  const panel = (title: string, icon: IconName, body: string) => (
    <Card className="flex min-w-0 flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-semibold">{title}</h2>
        <Badge>{t("common.soon")}</Badge>
      </div>
      <div className="flex flex-1 flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-line px-4 py-8 text-center text-sm text-muted">
        <Icon name={icon} />
        <p className="max-w-xs">{body}</p>
      </div>
    </Card>
  );

  return (
    <>
      <PageHeader title={t("analyst.title")} description={t("analyst.intro")} />
      {!datasets.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : items.length === 0 ? (
        <EmptyState icon="datasets" title={t("datasets.emptyTitle")} body={t("datasets.emptyBody")} />
      ) : (
        <Card className="flex flex-col gap-4">
          {/* A plain GET form: the choice is in the address and works without scripts. */}
          <LocalizedForm className="flex flex-wrap items-end gap-3">
            <label className="flex min-w-0 flex-1 flex-col gap-1.5 text-sm font-medium">
              {t("analyst.dataset")}
              <select
                key={selected?.id}
                name="dataset"
                defaultValue={selected?.id ?? ""}
                required
                className="w-full rounded-lg border border-field bg-surface px-3 py-2 text-base font-normal"
              >
                <option value="" disabled>
                  {t("analyst.choose")}
                </option>
                {items.map((dataset) => (
                  <option key={dataset.id} value={dataset.id}>
                    {dataset.name}
                  </option>
                ))}
              </select>
            </label>
            <button className={buttonClass("secondary")}>{t("analyst.show")}</button>
          </LocalizedForm>
          {selected ? (
            <DatasetCard dataset={selected} />
          ) : (
            <p className="text-sm text-muted">{t("analyst.noDataset")}</p>
          )}
        </Card>
      )}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="flex min-w-0 flex-col gap-4">
          <Card className="flex flex-col items-start gap-3">
            <h2 className="font-semibold">{t("analyst.preview")}</h2>
            <p className="text-sm text-muted">{t("analyst.previewNote")}</p>
            {selected && (
              <Link href={`/datasets/${selected.id}`} className={buttonClass("secondary")}>
                <Icon name="table" className="size-4" />
                {t("analyst.openPreview")}
              </Link>
            )}
          </Card>
          <div className="grid gap-4 md:grid-cols-2">
            {panel(t("analyst.results"), "history", t("analyst.resultsSoon"))}
            {panel(t("analyst.chart"), "chart", t("analyst.chartSoon"))}
          </div>
        </div>
        <Card className="flex min-h-80 flex-col gap-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-semibold">{t("analyst.conversation")}</h2>
            <Badge>{t("common.soon")}</Badge>
          </div>
          <p className="flex flex-1 items-center justify-center text-center text-sm text-muted">
            {t("analyst.conversationSoon")}
          </p>
          <div className="flex gap-2">
            <input
              disabled
              aria-label={t("analyst.ask")}
              placeholder={t("analyst.ask")}
              className="min-w-0 flex-1 rounded-lg border border-line bg-canvas px-3 py-2 text-sm"
            />
            <button disabled aria-label={t("analyst.send")} className={buttonClass("primary", "!px-3")}>
              <Icon name="send" className="size-4" />
            </button>
          </div>
        </Card>
      </div>
    </>
  );
}
