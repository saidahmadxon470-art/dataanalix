import { getTranslations } from "next-intl/server";

import type { KnowledgeSource, KnowledgeVersion } from "@dataanalix/shared-types";

import { CATEGORIES, DIFFICULTIES, LANGUAGES } from "@/lib/knowledge";
import type { FormState } from "@/lib/form-state";

import { ActionForm, type Field } from "./action-form";

type Defaults = Partial<
  Pick<
    KnowledgeVersion,
    | "category"
    | "difficulty"
    | "topic"
    | "title"
    | "summary"
    | "body"
    | "source_id"
    | "source_ref"
  >
> & { tags?: string[]; slug?: string; language?: string };

/** The wording of one version, with everything a reviewer needs to judge it. */
export async function KnowledgeForm({
  action,
  sources,
  defaults = {},
  identity,
  hidden,
  submitLabel,
}: {
  action: (state: FormState, form: FormData) => Promise<FormState>;
  sources: KnowledgeSource[];
  defaults?: Defaults;
  /** A new entry also needs its short name and language; a new version keeps them. */
  identity: boolean;
  hidden?: Record<string, string>;
  submitLabel: string;
}) {
  const t = await getTranslations("knowledge");
  const fields: Field[] = [
    ...(identity
      ? ([
          {
            name: "slug",
            label: t("field_slug"),
            hint: t("hint_slug"),
            maxLength: 79,
            defaultValue: defaults.slug,
          },
          {
            name: "language",
            label: t("field_language"),
            type: "select",
            defaultValue: defaults.language ?? "en",
            options: LANGUAGES.map((v) => ({ value: v, label: t(`lang_${v}`) })),
          },
        ] satisfies Field[])
      : []),
    {
      name: "category",
      label: t("field_category"),
      type: "select",
      defaultValue: defaults.category ?? "statistics",
      options: CATEGORIES.map((v) => ({ value: v, label: t(`category_${v}`) })),
    },
    {
      name: "difficulty",
      label: t("field_difficulty"),
      type: "select",
      defaultValue: defaults.difficulty ?? "beginner",
      options: DIFFICULTIES.map((v) => ({ value: v, label: t(`difficulty_${v}`) })),
    },
    { name: "topic", label: t("field_topic"), maxLength: 120, defaultValue: defaults.topic },
    {
      name: "tags",
      label: t("field_tags"),
      hint: t("hint_tags"),
      optional: true,
      maxLength: 400,
      defaultValue: defaults.tags?.join(", "),
    },
    { name: "title", label: t("field_title"), maxLength: 200, defaultValue: defaults.title },
    {
      name: "summary",
      label: t("field_summary"),
      hint: t("hint_summary"),
      type: "textarea",
      maxLength: 600,
      defaultValue: defaults.summary,
    },
    {
      name: "body",
      label: t("field_body"),
      hint: t("hint_body"),
      type: "textarea",
      maxLength: 8000,
      defaultValue: defaults.body,
    },
    {
      name: "source_id",
      label: t("field_source"),
      type: "select",
      defaultValue: defaults.source_id ?? "",
      options: [
        { value: "", label: t("sourceNone") },
        ...sources.map((s) => ({ value: s.id, label: s.name })),
      ],
    },
    {
      name: "source_ref",
      label: t("field_source_ref"),
      hint: t("hint_source_ref"),
      optional: true,
      maxLength: 300,
      defaultValue: defaults.source_ref ?? undefined,
    },
    { name: "change_note", label: t("field_change_note"), optional: true, maxLength: 500 },
  ];
  return <ActionForm action={action} fields={fields} hidden={hidden} submitLabel={submitLabel} />;
}
