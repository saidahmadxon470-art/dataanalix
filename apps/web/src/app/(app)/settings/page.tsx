import type { Metadata } from "next";
import { getFormatter, getTranslations } from "next-intl/server";

import { deleteAccount, updatePreferences, updateProfile } from "@/actions/account";
import { requestPasswordChange } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { AIConnection } from "@/components/ai-connection";
import { AvatarEditor } from "@/components/avatar-editor";
import { Card, PageHeader, Section } from "@/components/card";
import { NotificationForm } from "@/components/notification-form";
import { SignOutOthers } from "@/components/sign-out-others";
import { ErrorState } from "@/components/states";
import { LOCALE_NAMES, LOCALES } from "@/i18n/config";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getAIStatus, getProfile } from "@/lib/data";
import { createClient } from "@/lib/supabase/server";
import { THEMES } from "@/lib/theme";
import type { AccountEvent } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("settings"))("title") };
}

const SECTIONS = ["profile", "preferences", "notifications", "security", "privacy"] as const;

export default async function SettingsPage() {
  const user = await requireUser();
  const [t, format, profile, ai, events, auth] = await Promise.all([
    getTranslations(),
    getFormatter(),
    getProfile(),
    getAIStatus(),
    api<AccountEvent[]>("/me/events"),
    createClient().then((client) => client.auth.getUser()),
  ]);
  if (!profile.ok) return <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />;
  const me = profile.data;
  const authUser = auth.data.user;
  const when = (iso: string) => format.dateTime(new Date(iso), "time");

  return (
    <>
      <PageHeader title={t("settings.title")} description={t("settings.intro")} />
      <nav aria-label={t("settings.sections")} className="flex flex-wrap gap-2">
        {SECTIONS.map((id) => (
          <a
            key={id}
            href={`#${id}`}
            className="rounded-full border border-line bg-surface px-3 py-1.5 text-sm font-medium hover:bg-canvas"
          >
            {t(`settings.nav.${id}`)}
          </a>
        ))}
      </nav>

      <div className="mx-auto flex w-full max-w-3xl flex-col gap-10">
        <div id="profile" className="scroll-mt-20">
          <Section title={t("settings.profile")}>
            <Card className="flex flex-col gap-6">
              <AvatarEditor
                initial={(me.full_name || me.email || "?").trim().charAt(0).toUpperCase()}
                version={me.has_avatar ? me.avatar_version : null}
              />
              <ActionForm
                action={updateProfile}
                submitLabel={t("settings.save")}
                fields={[
                  {
                    name: "fullName",
                    label: t("fields.fullName"),
                    autoComplete: "name",
                    maxLength: 120,
                    defaultValue: me.full_name ?? "",
                  },
                ]}
              />
              <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2 border-t border-line pt-4 text-sm">
                <dt className="text-muted">{t("fields.email")}</dt>
                <dd className="break-words">{me.email}</dd>
                <dt className="text-muted">{t("settings.created")}</dt>
                <dd>{format.dateTime(new Date(me.created_at), "date")}</dd>
              </dl>
              <p className="text-xs text-muted">{t("settings.emailHint")}</p>
            </Card>
          </Section>
        </div>

        <div id="preferences" className="flex scroll-mt-20 flex-col gap-8">
          <Section title={t("settings.preferences")}>
            <Card>
              <ActionForm
                action={updatePreferences}
                submitLabel={t("settings.save")}
                fields={[
                  {
                    name: "locale",
                    label: t("fields.preferredLanguage"),
                    type: "select",
                    defaultValue: me.locale,
                    options: LOCALES.map((value) => ({ value, label: LOCALE_NAMES[value] })),
                  },
                  {
                    name: "theme",
                    label: t("settings.theme"),
                    type: "select",
                    defaultValue: me.theme,
                    hint: t("settings.themeHint"),
                    options: THEMES.map((value) => ({ value, label: t(`settings.themes.${value}`) })),
                  },
                ]}
              />
            </Card>
          </Section>
          <Section title={t("ai.title")}>
            {ai.ok ? (
              <AIConnection status={ai.data} />
            ) : (
              <ErrorState message={t("errors.unavailable")} retry={t("common.retry")} />
            )}
          </Section>
        </div>

        <div id="notifications" className="scroll-mt-20">
          <Section title={t("settings.notifications")}>
            <Card>
              <NotificationForm product={me.notify_product} usage={me.notify_usage} />
            </Card>
          </Section>
        </div>

        <div id="security" className="scroll-mt-20">
          <Section title={t("settings.security")}>
            <Card className="flex flex-col gap-6">
              <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2 text-sm">
                <dt className="text-muted">{t("settings.signInMethod")}</dt>
                <dd>{t("settings.methodPassword")}</dd>
                <dt className="text-muted">{t("settings.emailVerified")}</dt>
                <dd>
                  {authUser?.email_confirmed_at
                    ? t("settings.yes", { date: when(authUser.email_confirmed_at) })
                    : t("settings.no")}
                </dd>
                <dt className="text-muted">{t("settings.lastSignIn")}</dt>
                <dd>{authUser?.last_sign_in_at ? when(authUser.last_sign_in_at) : "—"}</dd>
              </dl>
              <div className="flex flex-col gap-3 border-t border-line pt-4">
                <p className="text-sm text-muted">{t("settings.passwordHint")}</p>
                <ActionForm
                  action={requestPasswordChange}
                  variant="secondary"
                  submitLabel={t("settings.changePassword")}
                />
              </div>
              <div className="flex flex-col gap-3 border-t border-line pt-4">
                <p className="text-sm text-muted">{t("settings.sessionsHint")}</p>
                <SignOutOthers />
              </div>
              <div className="flex flex-col gap-2 border-t border-line pt-4">
                <h3 className="text-sm font-semibold">{t("settings.activity")}</h3>
                {!events.ok ? (
                  <p className="text-sm text-muted">{t("errors.unavailable")}</p>
                ) : events.data.length === 0 ? (
                  <p className="text-sm text-muted">{t("settings.activityEmpty")}</p>
                ) : (
                  <ul className="flex flex-col gap-1 text-sm">
                    {events.data.map((event, at) => (
                      <li key={at} className="flex flex-wrap justify-between gap-x-4">
                        <span>{t(`settings.events.${event.event}`)}</span>
                        <span className="text-muted">{when(event.created_at)}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </Card>
          </Section>
        </div>

        <div id="privacy" className="scroll-mt-20">
          <Section title={t("settings.privacy")}>
            <Card className="flex flex-col gap-4">
              <p className="text-sm text-muted">{t("settings.privacyIntro")}</p>
              <details className="rounded-lg border border-red-200 p-4">
                <summary className="text-sm font-semibold text-red-700">
                  {t("settings.deleteTitle")}
                </summary>
                <div className="mt-4 flex flex-col gap-4">
                  <p className="text-sm">{t("settings.deleteLead")}</p>
                  <ul className="list-disc space-y-1 pl-5 text-sm">
                    {(["data", "files", "usage", "account", "irreversible"] as const).map((key) => (
                      <li key={key}>{t(`settings.deleteList.${key}`)}</li>
                    ))}
                  </ul>
                  <p className="text-xs text-muted">{t("settings.deleteKept")}</p>
                  <ActionForm
                    action={deleteAccount}
                    variant="danger"
                    submitLabel={t("settings.deleteSubmit")}
                    fields={[
                      {
                        name: "confirmEmail",
                        label: t("settings.deleteConfirm", { email: user.email }),
                        type: "email",
                        autoComplete: "off",
                      },
                    ]}
                  />
                </div>
              </details>
            </Card>
          </Section>
        </div>
      </div>
    </>
  );
}
