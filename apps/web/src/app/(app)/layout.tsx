import { cookies } from "next/headers";

import { AppShell } from "@/components/shell/app-shell";
import { requireUser } from "@/lib/auth/session";
import { getKnowledgeAccess, getProfile } from "@/lib/data";
import { TOOLS_COOKIE } from "@/lib/shell";

export default async function AppLayout({ children }: LayoutProps<"/">) {
  const user = await requireUser();
  const [profile, knowledge, saved] = await Promise.all([
    getProfile(),
    getKnowledgeAccess(),
    cookies(),
  ]);
  return (
    <AppShell
      email={user.email}
      name={profile.ok ? profile.data.full_name : null}
      avatar={profile.ok && profile.data.has_avatar ? profile.data.avatar_version : null}
      knowledge={knowledge}
      toolsOpen={saved.get(TOOLS_COOKIE)?.value === "1"}
    >
      {children}
    </AppShell>
  );
}
