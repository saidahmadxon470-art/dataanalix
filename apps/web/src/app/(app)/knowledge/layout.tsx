import { notFound } from "next/navigation";

import { requireUser } from "@/lib/auth/session";
import { getKnowledgeAccess } from "@/lib/data";

/** Only knowledge administrators see these pages; everyone else gets the usual "not found". */
export default async function KnowledgeLayout({ children }: LayoutProps<"/">) {
  await requireUser();
  if (!(await getKnowledgeAccess())) notFound();
  return children;
}
