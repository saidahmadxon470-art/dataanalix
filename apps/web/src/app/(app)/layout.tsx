import { AppShell } from "@/components/shell/app-shell";
import { requireUser } from "@/lib/auth/session";
import { getProfile } from "@/lib/data";

export default async function AppLayout({ children }: LayoutProps<"/">) {
  const user = await requireUser();
  const profile = await getProfile();
  return (
    <AppShell email={user.email} name={profile.ok ? profile.data.full_name : null}>
      {children}
    </AppShell>
  );
}
