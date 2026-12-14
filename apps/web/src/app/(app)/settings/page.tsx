import type { Metadata } from "next";

import { updateProfile } from "@/actions/account";
import { requestPasswordChange } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { Card, PageHeader, Section } from "@/components/card";
import { ErrorState } from "@/components/states";
import { requireUser } from "@/lib/auth/session";
import { getProfile } from "@/lib/data";
import { formatDate } from "@/lib/format";
import { getDictionary, getLocale } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getDictionary()).settings.title };
}

export default async function SettingsPage() {
  await requireUser();
  const [t, locale, profile] = await Promise.all([getDictionary(), getLocale(), getProfile()]);
  if (!profile.ok) return <ErrorState message={t.errors.unavailable} retry={t.common.retry} />;

  return (
    <>
      <PageHeader title={t.settings.title} description={t.settings.intro} />
      <div className="grid items-start gap-8 lg:grid-cols-2">
        <Section title={t.settings.profile}>
          <Card>
            <ActionForm
              action={updateProfile}
              submitLabel={t.profile.save}
              fields={[
                {
                  name: "fullName",
                  label: t.fields.fullName,
                  autoComplete: "name",
                  maxLength: 120,
                  defaultValue: profile.data.full_name ?? "",
                },
                {
                  name: "locale",
                  label: t.fields.preferredLanguage,
                  type: "select",
                  defaultValue: profile.data.locale,
                  options: [
                    { value: "uz", label: "O'zbekcha" },
                    { value: "en", label: "English" },
                  ],
                },
              ]}
            />
          </Card>
        </Section>

        <div className="flex flex-col gap-8">
          <Section title={t.settings.account}>
            <Card>
              <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2 text-sm">
                <dt className="text-muted">{t.fields.email}</dt>
                <dd className="break-words">{profile.data.email}</dd>
                <dt className="text-muted">{t.profile.created}</dt>
                <dd>{formatDate(profile.data.created_at, locale)}</dd>
              </dl>
            </Card>
          </Section>
          <Section title={t.settings.security}>
            <Card className="flex flex-col gap-3">
              <p className="text-sm text-muted">{t.settings.passwordHint}</p>
              <ActionForm
                action={requestPasswordChange}
                variant="secondary"
                submitLabel={t.settings.changePassword}
              />
            </Card>
          </Section>
        </div>
      </div>
    </>
  );
}
