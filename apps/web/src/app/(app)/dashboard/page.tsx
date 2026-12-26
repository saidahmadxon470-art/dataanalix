import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";
import { Suspense } from "react";

import { AskBox } from "@/components/ask-box";
import { buttonClass, fieldClass } from "@/components/button";
import { Card } from "@/components/card";
import { DeskSkeleton } from "@/components/desk/desk";
import { FirstDesk } from "@/components/desk/first-desk";
import { Dialog } from "@/components/dialog";
import { ErrorState } from "@/components/states";
import { Fold } from "@/components/ui";
import { UploadPanel } from "@/components/upload-panel";
import { requireUser } from "@/lib/auth/session";
import { getAIStatus, getDatasets, getProfile, getProjects } from "@/lib/data";
import { queryOf } from "@/lib/desk";
import { one } from "@/lib/list-query";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("nav"))("home") };
}

/** One file at a time, the newest first: how much was sold, better or worse, and what to do. */
export default async function HomePage({ searchParams }: PageProps<"/dashboard">) {
  await requireUser();
  const raw = await searchParams;
  const [t, profile, datasets, projects, ai] = await Promise.all([
    getTranslations(),
    getProfile(),
    getDatasets(),
    getProjects(),
    getAIStatus(),
  ]);
  const name = profile.ok ? profile.data.full_name?.trim().split(/\s+/)[0] : null;
  const greeting = name ? t("home.greetingName", { name }) : t("home.greeting");
  const title = <h1 className="text-3xl font-bold tracking-tight break-words">{greeting}</h1>;
  if (!datasets.ok || !projects.ok) {
    return (
      <>
        {title}
        <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
      </>
    );
  }
  const files = datasets.data.items.filter((d) => d.status === "ready" && d.uploaded_at);
  const file = files.find((d) => d.id === one(raw, "file")) ?? files[0];

  if (!file) {
    return (
      <>
        {title}
        <Card className="flex flex-col gap-6 sm:!p-8">
          <div>
            <h2 className="text-2xl font-bold tracking-tight">{t("home.startTitle")}</h2>
            <p className="mt-1 text-muted">{t("home.startBody")}</p>
          </div>
          <UploadPanel projects={projects.data.items} welcome />
          <Fold label={t("home.whereTitle")}>
            <p className="max-w-prose text-muted">{t("home.whereBody")}</p>
          </Fold>
        </Card>
        <ol className="grid gap-5 px-1 sm:grid-cols-3">
          {([1, 2, 3] as const).map((n) => (
            <li key={n} className="flex gap-3">
              <span className="figure flex size-9 shrink-0 items-center justify-center rounded-full bg-brand-600 font-semibold text-white">
                {n}
              </span>
              <span>
                <span className="block font-semibold">{t(`home.step${n}`)}</span>
                <span className="block text-sm text-muted">{t(`home.step${n}Body`)}</span>
              </span>
            </li>
          ))}
        </ol>
      </>
    );
  }

  const query = { days: 30, ...queryOf((name) => one(raw, name)) };
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 px-1">
        {title}
        <div className="flex max-w-full flex-wrap items-center gap-2">
          {files.length > 1 && (
            <form action="/dashboard" className="flex min-w-0 items-center gap-2">
              <select
                key={file.id}
                name="file"
                aria-label={t("home.file")}
                defaultValue={file.id}
                className={`${fieldClass} !w-auto max-w-56 truncate !rounded-full !pl-4`}
              >
                {files.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <button className={buttonClass("secondary")}>{t("home.show")}</button>
            </form>
          )}
          <Dialog
            icon="plus"
            label={t("home.newFile")}
            title={t("home.newFileTitle")}
            closeLabel={t("common.close")}
          >
            <UploadPanel projects={projects.data.items} />
          </Dialog>
        </div>
      </div>
      {files.length === 1 && <p className="-mt-5 px-1 text-muted">{file.name}</p>}
      <Suspense key={file.id} fallback={<DeskSkeleton note={t("desk.loading")} />}>
        <FirstDesk
          dataset={file}
          query={query}
          mode="home"
          aside={ai.ok && ai.data.available ? <AskBox datasetId={file.id} /> : null}
        />
      </Suspense>
    </>
  );
}
