import { AppShell } from "@/components/shell/app-shell";
import { requireUser } from "@/lib/auth/session";
import { getKnowledgeAccess, getProfile } from "@/lib/data";

export default async function AppLayout({ children }: LayoutProps<"/">) {
  const user = await requireUser();
  const [profile, knowledge] = await Promise.all([getProfile(), getKnowledgeAccess()]);
  return (
    <AppShell email={user.email} name={profile.ok ? profile.data.full_name : null}
      knowledge={knowledge}
    >
      {children}
    </AppShell>
  );
}
