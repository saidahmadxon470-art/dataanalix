import { getTranslations } from "next-intl/server";

import { logIn } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { AuthCard, Notice, TextLink } from "@/components/ui";
import { safeNext } from "@/lib/auth/routes";

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const [t, params] = await Promise.all([getTranslations(), searchParams]);
  return (
    <AuthCard title={t("login.title")}>
      {params.reason === "expired" && <Notice>{t("login.expired")}</Notice>}
      {params.reason === "deleted" && <Notice>{t("login.deleted")}</Notice>}
      {params.reason === "signedout" && <Notice>{t("login.signedOut")}</Notice>}
      <ActionForm
        action={logIn}
        hidden={{ next: safeNext(params.next) }}
        submitLabel={t("login.submit")}
        fields={[
          { name: "email", label: t("fields.email"), type: "email", autoComplete: "email" },
          {
            name: "password",
            label: t("fields.password"),
            type: "password",
            autoComplete: "current-password",
          },
        ]}
      />
      <p className="text-sm">
        <TextLink href="/forgot-password">{t("login.forgot")}</TextLink>
      </p>
      <p className="text-sm">
        {t("login.noAccount")} <TextLink href="/signup">{t("login.signup")}</TextLink>
      </p>
    </AuthCard>
  );
}
