import { useTranslations } from "next-intl";

import { createProject } from "@/actions/account";
import type { Workspace } from "@dataanalix/shared-types";

import { ActionForm, type Field } from "./action-form";
import { Dialog } from "./dialog";

export function NewProject({
  workspaces,
  workspaceId,
  variant,
}: {
  workspaces: Workspace[];
  /** Fixed when the button is on a workspace's own page. */
  workspaceId?: string;
  variant?: "primary" | "secondary";
}) {
  const t = useTranslations();
  const fields: Field[] = [
    { name: "projectName", label: t("fields.projectName"), maxLength: 120 },
    { name: "description", label: t("fields.description"), type: "textarea", optional: true },
  ];
  // Asked only when there is a real choice.
  if (!workspaceId && workspaces.length > 1) {
    fields.push({
      name: "workspaceId",
      label: t("fields.workspace"),
      type: "select",
      options: workspaces.map((w) => ({ value: w.id, label: w.name })),
    });
  }
  return (
    <Dialog
      label={t("projects.new")}
      title={t("projects.new")}
      closeLabel={t("common.close")}
      icon="plus"
      variant={variant}
    >
      <ActionForm
        action={createProject}
        hidden={workspaceId ? { workspaceId } : {}}
        fields={fields}
        submitLabel={t("projects.create")}
      />
    </Dialog>
  );
}
