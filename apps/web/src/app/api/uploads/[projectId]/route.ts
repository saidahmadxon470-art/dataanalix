import { api } from "@/lib/api";
import { getUser } from "@/lib/auth/session";
import { refuse } from "@/lib/cleaning-proxy";
import { supabasePublicUrl } from "@/lib/env";
import { isUuid } from "@/lib/format";
import { projectFor } from "@/lib/home-project";
import { isSameOrigin } from "@/lib/same-origin";
import type { UploadStart } from "@dataanalix/shared-types";

/**
 * Says where the browser may send a file: straight to Supabase, which keeps it. The address takes
 * that one file and nothing else, so the access token stays on the server. "new" in place of a
 * folder: the one the person uses, made now if there is none.
 */
export async function POST(request: Request, { params }: RouteContext<"/api/uploads/[projectId]">) {
  // Only this site's own pages may act with the visitor's cookie.
  if (!isSameOrigin(request)) return refuse(403, "forbidden");
  if (!(await getUser())) return refuse(401, "unauthorized");
  const { projectId } = await params;
  if (projectId !== "new" && !isUuid(projectId)) return refuse(404, "not_found");

  const file = await request.json().catch(() => null);
  const project = await projectFor(projectId);
  if (!project.ok) return refuse(project.status, project.code);
  const result = await api<UploadStart>(`/projects/${project.data}/uploads`, {
    method: "POST",
    body: file,
  });
  if (!result.ok) return refuse(result.status, result.code);
  const url = new URL(result.data.path, supabasePublicUrl());
  return Response.json(
    { ...result.data, url },
    { status: 201, headers: { "Cache-Control": "private, no-store" } },
  );
}
