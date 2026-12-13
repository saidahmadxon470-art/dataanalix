import { resetPassword } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { AuthCard, Notice, TextLink } from "@/components/ui";
import { canSetNewPassword, requireUser } from "@/lib/auth/session";
import { MIN_PASSWORD } from "@/lib/auth/validation";
import { getDictionary } from "@/lib/i18n/server";

export default async function ResetPasswordPage() {
  const user = await requireUser();
  const t = await getDictionary();
  const password = { type: "password", autoComplete: "new-password", minLength: MIN_PASSWORD } as const;

  if (!(await canSetNewPassword(user))) {
    return (
      <AuthCard title={t.reset.title}>
        <Notice>{t.reset.needLink}</Notice>
        <p className="text-sm">
          <TextLink href="/dashboard">{t.workspace.back}</TextLink>
        </p>
      </AuthCard>
    );
  }
  return (
    <AuthCard title={t.reset.title}>
      <ActionForm
        action={resetPassword}
        submitLabel={t.reset.submit}
        fields={[
          { name: "password", label: t.fields.newPassword, hint: t.passwordHint, ...password },
          { name: "confirmPassword", label: t.fields.confirmPassword, ...password },
        ]}
      />
    </AuthCard>
  );
}
