import { getTranslations } from "next-intl/server";

import { confirmEmail } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { AuthCard, Notice, TextLink } from "@/components/ui";

/** Where the links in emails land. Nothing happens until the button is pressed. */
export default async function ConfirmPage({ searchParams }: PageProps<"/auth/confirm">) {
  const [t, params] = await Promise.all([getTranslations(), searchParams]);
  const { token_hash: tokenHash, type } = params;
  const valid = typeof tokenHash === "string" && (type === "email" || type === "recovery");

  return (
    <AuthCard title={type === "recovery" ? t("confirm.recoveryTitle") : t("confirm.emailTitle")}>
      {valid ? (
        <ActionForm
          action={confirmEmail}
          hidden={{ token_hash: tokenHash, type }}
          submitLabel={t("confirm.button")}
        />
      ) : (
        <Notice>{t("errors.linkInvalid")}</Notice>
      )}
      <p className="text-sm">
        <TextLink href="/login">{t("forgot.back")}</TextLink>
      </p>
    </AuthCard>
  );
}
