import { getTranslations } from "next-intl/server";

import { api } from "@/lib/api";
import type { UploadLimits } from "@dataanalix/shared-types";

import { ErrorState } from "./states";
import { Uploader } from "./uploader";

/** The uploader with its limits, or why files cannot be taken right now. */
export async function UploadPanel({
  projects,
  welcome,
  open,
}: {
  projects: { id: string; name: string }[];
  welcome?: boolean;
  open?: "home" | "file";
}) {
  const [t, limits] = await Promise.all([
    getTranslations(),
    api<UploadLimits>("/uploads/limits"),
  ]);
  if (!limits.ok) {
    return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  }
  return (
    <Uploader
      projects={projects.map(({ id, name }) => ({ id, name }))}
      maxBytes={limits.data.max_bytes}
      welcome={welcome}
      open={open}
    />
  );
}
