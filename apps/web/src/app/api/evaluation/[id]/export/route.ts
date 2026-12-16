import { redirect } from "next/navigation";

import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { EvaluationResult, EvaluationRun } from "@dataanalix/shared-types";

/** A run with every case, as a file. The API refuses anyone who is not an administrator. */
export async function GET(_: Request, { params }: RouteContext<"/api/evaluation/[id]/export">) {
  await requireUser();
  const { id } = await params;
  if (!isUuid(id)) redirect("/evaluation");

  const [run, results] = await Promise.all([
    api<EvaluationRun>(`/evaluation/runs/${id}`),
    api<EvaluationResult[]>(`/evaluation/runs/${id}/results`, { timeout: 20000 }),
  ]);
  if (!run.ok || !results.ok) redirect("/evaluation");

  return new Response(JSON.stringify({ ...run.data, results: results.data }, null, 2), {
    headers: {
      "content-type": "application/json; charset=utf-8",
      "content-disposition": `attachment; filename="evaluation-${id}.json"`,
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
    },
  });
}
