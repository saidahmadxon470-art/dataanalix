import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/card";
import { CombineWorkspace } from "@/components/combine-workspace";
import { EmptyState, ErrorState } from "@/components/states";
import { BackLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { one } from "@/lib/list-query";
import type { Dataset, Page } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("combine"))("title") };
}

/** Several files made into one: months under one another, or a price list joined to the sales. */
export default async function CombinePage({ searchParams }: PageProps<"/datasets/combine">) {
  await requireUser();
  const [t, raw, files] = await Promise.all([
    getTranslations(),
    searchParams,
    api<Page<Dataset>>("/datasets?limit=100&status=ready"),
  ]);
  const ready = files.ok ? files.data.items.filter((file) => file.uploaded_at !== null) : [];
  return (
    <>
      <BackLink href="/datasets">{t("datasets.title")}</BackLink>
      <PageHeader title={t("combine.title")} description={t("combine.intro")} />
      {!files.ok ? (
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      ) : ready.length < 2 ? (
        <EmptyState icon="table" title={t("combine.fewTitle")} body={t("combine.fewBody")} />
      ) : (
        <CombineWorkspace
          files={ready.map(({ id, name, row_count }) => ({ id, name, rows: row_count }))}
          chosen={one(raw, "file")}
        />
      )}
    </>
  );
}
