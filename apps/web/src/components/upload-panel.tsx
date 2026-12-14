import Link from "next/link";
import { getTranslations } from "next-intl/server";

import { api } from "@/lib/api";
import type { UploadLimits } from "@dataanalix/shared-types";

import { buttonClass } from "./button";
import { EmptyState, ErrorState } from "./states";
import { Uploader } from "./uploader";

/** The uploader with its limits, or what stands in the way of using it. */
export async function UploadPanel({ projects }: { projects: { id: string; name: string }[] }) {
  const [t, limits] = await Promise.all([
    getTranslations(),
    api<UploadLimits>("/uploads/limits"),
  ]);
  if (!limits.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  if (projects.length === 0) {
    return (
      <EmptyState
        icon="upload"
        title={t("upload.needProjectTitle")}
        body={t("upload.needProject")}
        action={
          <Link href="/projects" className={buttonClass("primary")}>
            {t("projects.new")}
          </Link>
        }
      />
    );
  }
  return (
    <Uploader
      projects={projects.map(({ id, name }) => ({ id, name }))}
      maxBytes={limits.data.max_bytes}
    />
  );
}
