import { getTranslations } from "next-intl/server";

import { resendVerification } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { AuthCard, Notice, TextLink } from "@/components/ui";

export default async function VerifyEmailPage({ searchParams }: PageProps<"/verify-email">) {
  const [t, params] = await Promise.all([getTranslations(), searchParams]);
  return (
    <AuthCard title={t("verify.title")}>
      <Notice>{params.reason === "unconfirmed" ? t("verify.unconfirmed") : t("verify.body")}</Notice>
      <ActionForm action={resendVerification} submitLabel={t("verify.resend")} />
      <p className="text-sm">
        <TextLink href="/login">{t("forgot.back")}</TextLink>
      </p>
    </AuthCard>
  );
}
