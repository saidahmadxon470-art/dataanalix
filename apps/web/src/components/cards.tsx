import { useFormatter, useTranslations } from "next-intl";

import type { AnalysisRunListItem, Dataset, Project } from "@dataanalix/shared-types";

import { Badge, type Tone } from "./badge";
import { Row, Rows } from "./rows";
import type en from "../../messages/en.json";

export const DATASET_TONE: Record<Dataset["status"], Tone> = {
  pending: "wait",
  uploading: "wait",
  ready: "good",
  failed: "bad",
};

export function ProjectList({ projects }: { projects: Project[] }) {
  const t = useTranslations("projects");
  return (
    <Rows>
      {projects.map((project) => (
        <Row
          key={project.id}
          href={`/projects/${project.id}`}
          icon="projects"
          title={project.name}
          note={project.description || t("datasetCount", { count: project.datasets })}
        />
      ))}
    </Rows>
  );
}

/** Files, the newest first. What is usual about one is not said: only what needs attention. */
export function FileList({ files }: { files: Dataset[] }) {
  const t = useTranslations("datasets");
  const format = useFormatter();
  return (
    <Rows>
      {files.map((file) => {
        const date = format.dateTime(new Date(file.uploaded_at ?? file.created_at), "date");
        return (
          <Row
            key={file.id}
            href={`/datasets/${file.id}`}
            icon={file.parent_id ? "broom" : file.combined_from ? "copy" : "table"}
            title={file.name}
            note={
              file.parent_name
                ? t("madeFrom", { name: file.parent_name })
                : file.row_count === null
                  ? t("uploadedOn", { date })
                  : t("rowsOn", { count: file.row_count, date })
            }
            aside={
              <>
                {file.parent_id && (
                  <span className="max-sm:hidden">
                    <Badge tone="brand">{t("cleaned")}</Badge>
                  </span>
                )}
                {file.combined_from && (
                  <span className="max-sm:hidden">
                    <Badge tone="brand">{t("combined")}</Badge>
                  </span>
                )}
                {file.status !== "ready" && (
                  <Badge tone={DATASET_TONE[file.status]}>{t(`status.${file.status}`)}</Badge>
                )}
              </>
            }
          />
        );
      })}
    </Rows>
  );
}

const RUN_TONE: Record<AnalysisRunListItem["status"], Tone> = {
  queued: "neutral",
  running: "wait",
  succeeded: "good",
  failed: "bad",
};

/** The label of an operation; a name this version does not know is shown as it is. */
export function useOperationLabel() {
  const t = useTranslations("history");
  return (operation: string) => {
    if (operation === "clean") return t("cleaning");
    const key = `operations.${operation}` as `operations.${keyof typeof en.history.operations}`;
    return t.has(key) ? t(key) : operation;
  };
}

export function AnalysisList({ runs }: { runs: AnalysisRunListItem[] }) {
  const t = useTranslations("history");
  const format = useFormatter();
  const label = useOperationLabel();
  return (
    <Rows>
      {runs.map((run) => (
        <Row
          key={run.id}
          href={`/history/${run.id}`}
          icon={run.operation === "clean" ? "broom" : "history"}
          title={label(run.operation)}
          note={t("lineNote", {
            name: run.dataset_name ?? t("fileGone"),
            date: format.dateTime(new Date(run.created_at), "date"),
          })}
          aside={
            run.status === "succeeded" ? (
              run.rows_used !== null && (
                <span className="text-sm text-muted max-sm:hidden">
                  {t("rowsUsed", { count: run.rows_used })}
                </span>
              )
            ) : (
              <Badge tone={RUN_TONE[run.status]}>{t(`status.${run.status}`)}</Badge>
            )
          }
        />
      ))}
    </Rows>
  );
}
