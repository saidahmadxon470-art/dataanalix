import { notFound } from "next/navigation";

import { requireUser } from "@/lib/auth/session";
import { getKnowledgeAccess } from "@/lib/data";

/** Administrators only (the same list as the knowledge base); others get "not found". */
export default async function EvaluationLayout({ children }: LayoutProps<"/">) {
  await requireUser();
  if (!(await getKnowledgeAccess())) notFound();
  return children;
}
