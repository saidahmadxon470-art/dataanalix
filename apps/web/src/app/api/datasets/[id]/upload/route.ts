import { api } from "@/lib/api";
import { getUser } from "@/lib/auth/session";
import { refuse } from "@/lib/cleaning-proxy";
import { isUuid } from "@/lib/format";
import { isSameOrigin } from "@/lib/same-origin";
import type { Dataset } from "@dataanalix/shared-types";

type Context = RouteContext<"/api/datasets/[id]/upload">;

async function forward(request: Request, { params }: Context, method: "POST" | "DELETE") {
  // Only this site's own pages may act with the visitor's cookie.
  if (!isSameOrigin(request)) return refuse(403, "forbidden");
  if (!(await getUser())) return refuse(401, "unauthorized");
  const { id } = await params;
  if (!isUuid(id)) return refuse(404, "not_found");

  // The API reads the whole file, after waiting for its turn if others are being checked.
  const result = await api<Dataset>(`/datasets/${id}/upload`, { method, timeout: 240_000 });
  if (!result.ok) return refuse(result.status, result.code);
  return Response.json(result.data, { headers: { "Cache-Control": "private, no-store" } });
}

/** The file has been sent: the API checks it, and it becomes a dataset or is removed. */
export const POST = (request: Request, context: Context) => forward(request, context, "POST");

/** Gives up an upload that is not finished. */
export const DELETE = (request: Request, context: Context) => forward(request, context, "DELETE");
