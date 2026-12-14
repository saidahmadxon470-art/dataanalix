import { getTranslations } from "next-intl/server";

import { forgotPassword } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { AuthCard, TextLink } from "@/components/ui";

export default async function ForgotPasswordPage() {
  const t = await getTranslations();
  return (
    <AuthCard title={t("forgot.title")}>
      <ActionForm
        action={forgotPassword}
        submitLabel={t("forgot.submit")}
        fields={[{ name: "email", label: t("fields.email"), type: "email", autoComplete: "email" }]}
      />
      <p className="text-sm">
        <TextLink href="/login">{t("forgot.back")}</TextLink>
      </p>
    </AuthCard>
  );
}
