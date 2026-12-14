import { AppShell } from "@/components/shell/app-shell";
import { requireUser } from "@/lib/auth/session";
import { getProfile } from "@/lib/data";
import { getDictionary } from "@/lib/i18n/server";

export default async function AppLayout({ children }: LayoutProps<"/">) {
  const user = await requireUser();
  const [t, profile] = await Promise.all([getDictionary(), getProfile()]);
  return (
    <AppShell t={t} email={user.email} name={profile.ok ? profile.data.full_name : null}>
      {children}
    </AppShell>
  );
}
