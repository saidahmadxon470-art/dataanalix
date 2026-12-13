import { updateProfile } from "@/actions/account";
import { ActionForm } from "@/components/action-form";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getDictionary, getLocale } from "@/lib/i18n/server";
import type { Profile } from "@dataanalix/shared-types";

export default async function ProfilePage() {
  await requireUser();
  const [t, locale, profile] = await Promise.all([
    getDictionary(),
    getLocale(),
    api<Profile>("/me"),
  ]);
  if (!profile.ok) return <p role="alert">{t.errors.unavailable}</p>;
  const created = new Intl.DateTimeFormat(locale === "uz" ? "uz-UZ" : "en-GB", {
    dateStyle: "long",
    timeZone: "Asia/Tashkent",
  }).format(new Date(profile.data.created_at));

  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">{t.profile.title}</h1>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
        <dt className="text-zinc-500">{t.fields.email}</dt>
        <dd>{profile.data.email}</dd>
        <dt className="text-zinc-500">{t.profile.created}</dt>
        <dd>{created}</dd>
      </dl>
      <section className="max-w-sm">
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
      </section>
    </>
  );
}
