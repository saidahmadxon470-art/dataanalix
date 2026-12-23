import { getTranslations } from "next-intl/server";

import { signUp } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { AuthCard, TextLink } from "@/components/ui";
import { MIN_PASSWORD } from "@/lib/auth/validation";
import { supportEmail } from "@/lib/env";
import { inviteOnly } from "@/lib/supabase/beta";
import { createClient } from "@/lib/supabase/server";

export default async function SignupPage() {
  const t = await getTranslations();
  const password = { type: "password", autoComplete: "new-password", minLength: MIN_PASSWORD } as const;
  const invited = await inviteOnly(await createClient());
  const email = supportEmail();
  return (
    <AuthCard title={t("signup.title")}>
      {invited && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          {t("signup.beta")}
          {email && ` ${t("signup.betaContact", { email })}`}
        </p>
      )}
      <ActionForm
        action={signUp}
        submitLabel={t("signup.submit")}
        fields={[
          { name: "fullName", label: t("fields.fullName"), autoComplete: "name", maxLength: 120 },
          { name: "email", label: t("fields.email"), type: "email", autoComplete: "email" },
          { name: "password", label: t("fields.password"), hint: t("passwordHint", { min: MIN_PASSWORD }), ...password },
          { name: "confirmPassword", label: t("fields.confirmPassword"), ...password },
        ]}
      />
      <p className="text-sm">
        {t("signup.haveAccount")} <TextLink href="/login">{t("login.title")}</TextLink>
      </p>
    </AuthCard>
  );
}
