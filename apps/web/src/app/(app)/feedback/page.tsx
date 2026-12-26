import type { Metadata } from "next";
import { getTranslations } from "next-intl/server";

import { sendFeedback } from "@/actions/feedback";
import { ActionForm } from "@/components/action-form";
import { Card, PageHeader } from "@/components/card";
import { requireUser } from "@/lib/auth/session";

const CATEGORIES = [
  "onboarding",
  "usability",
  "accuracy",
  "missing_feature",
  "reliability",
  "problem",
  "other",
] as const;

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("feedback"))("title") };
}

export default async function FeedbackPage() {
  await requireUser();
  const t = await getTranslations("feedback");

  return (
    <>
      <PageHeader title={t("title")} description={t("intro")} />
      <Card className="w-full max-w-2xl">
        <ActionForm
          action={sendFeedback}
          submitLabel={t("send")}
          fields={[
            {
              name: "category",
              label: t("category"),
              type: "select",
              options: CATEGORIES.map((value) => ({ value, label: t(`categories.${value}`) })),
            },
            {
              name: "message",
              label: t("message"),
              type: "textarea",
              maxLength: 2000,
              hint: t("messageHint"),
            },
            {
              name: "mayContact",
              label: t("mayContact"),
              type: "select",
              options: [
                { value: "no", label: t("no") },
                { value: "yes", label: t("yes") },
              ],
            },
          ]}
        />
      </Card>
    </>
  );
}
