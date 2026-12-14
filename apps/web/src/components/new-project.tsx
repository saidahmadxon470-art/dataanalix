import { createProject } from "@/actions/account";
import type { Dictionary } from "@/lib/i18n/dictionaries";
import type { Workspace } from "@dataanalix/shared-types";

import { ActionForm, type Field } from "./action-form";
import { Dialog } from "./dialog";

export function NewProject({
  t,
  workspaces,
  workspaceId,
  variant,
}: {
  t: Dictionary;
  workspaces: Workspace[];
  /** Fixed when the button is on a workspace's own page. */
  workspaceId?: string;
  variant?: "primary" | "secondary";
}) {
  const fields: Field[] = [
    { name: "projectName", label: t.fields.projectName, maxLength: 120 },
    { name: "description", label: t.fields.description, type: "textarea", optional: true },
  ];
  // Asked only when there is a real choice.
  if (!workspaceId && workspaces.length > 1) {
    fields.push({
      name: "workspaceId",
      label: t.fields.workspace,
      type: "select",
      options: workspaces.map((w) => ({ value: w.id, label: w.name })),
    });
  }
  return (
    <Dialog
      label={t.projects.new}
      title={t.projects.new}
      closeLabel={t.common.close}
      icon="plus"
      variant={variant}
    >
      <ActionForm
        action={createProject}
        hidden={workspaceId ? { workspaceId } : {}}
        fields={fields}
        submitLabel={t.projects.create}
      />
    </Dialog>
  );
}
