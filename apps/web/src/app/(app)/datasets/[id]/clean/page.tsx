import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations } from "next-intl/server";

import { PageHeader } from "@/components/card";
import { CleaningWorkspace } from "@/components/cleaning-workspace";
import { ErrorState } from "@/components/states";
import { TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { Dataset } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("cleaning"))("title") };
}

export default async function CleanPage({ params }: PageProps<"/datasets/[id]/clean">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) notFound();
  const [t, result] = await Promise.all([getTranslations(), api<Dataset>(`/datasets/${id}`)]);
  if (!result.ok) {
    if (result.status === 404) notFound();
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  const dataset = result.data;
  if (dataset.status !== "ready" || dataset.uploaded_at === null) notFound();

  return (
    <>
      <TextLink href={`/datasets/${dataset.id}`}>← {dataset.name}</TextLink>
      <PageHeader title={t("cleaning.title")} description={t("cleaning.intro")} />
      <CleaningWorkspace datasetId={dataset.id} datasetName={dataset.name} />
    </>
  );
}
