import { useTranslations } from "next-intl";

import { deleteProject, updateProject } from "@/actions/projects";
import type { Project } from "@dataanalix/shared-types";

import { ActionForm } from "./action-form";
import { Menu } from "./menu";

/** Edit and delete. Deleting says what goes with the folder and asks again. */
export function ProjectActions({ project }: { project: Project }) {
  const t = useTranslations();
  const goes = (
    [["files", project.datasets], ["charts", project.charts], ["analyses", project.runs]] as const
  ).flatMap(([what, count]) => (count > 0 ? [t(`datasets.goes.${what}`, { count })] : []));
  return (
    <Menu
      label={t("projects.more")}
      closeLabel={t("common.close")}
      items={[
        {
          label: t("projects.rename"),
          icon: "pencil",
          dialog: {
            title: t("projects.renameTitle"),
            body: (
              <ActionForm
                action={updateProject}
                hidden={{ projectId: project.id }}
                submitLabel={t("projects.save")}
                fields={[
                  {
                    name: "projectName",
                    label: t("fields.projectName"),
                    maxLength: 120,
                    defaultValue: project.name,
                  },
                  {
                    name: "description",
                    label: t("fields.description"),
                    type: "textarea",
                    optional: true,
                    defaultValue: project.description ?? "",
                  },
                ]}
              />
            ),
          },
        },
        {
          label: t("projects.delete"),
          icon: "trash",
          danger: true,
          dialog: {
            title: t("projects.deleteTitle"),
            body: (
              <>
                <p className="mb-4 flex flex-col gap-2 text-sm break-words text-muted">
                  {t("projects.deleteBody", { name: project.name })}
                  {goes.length > 0 && (
                    <strong className="text-red-700">
                      {t("projects.deleteImpact", { list: goes.join(", ") })}
                    </strong>
                  )}
                </p>
                <ActionForm
                  action={deleteProject}
                  hidden={{ projectId: project.id }}
                  submitLabel={t("projects.deleteConfirm")}
                  variant="danger"
                />
              </>
            ),
          },
        },
      ]}
    />
  );
}
