import { api } from "@/lib/api";
import { getUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { DataProfile } from "@dataanalix/shared-types";

const refuse = (status: number, code: string) => Response.json({ error: { code } }, { status });

/** A dataset's profile for the page. The API decides whose data it is. */
export async function GET(_: Request, { params }: RouteContext<"/api/datasets/[id]/profile">) {
  if (!(await getUser())) return refuse(401, "unauthorized");
  const { id } = await params;
  if (!isUuid(id)) return refuse(404, "not_found");

  const result = await api<DataProfile>(`/datasets/${id}/profile`, { timeout: 60_000 });
  if (!result.ok) return refuse(result.status, result.code);
  return Response.json(result.data, { headers: { "Cache-Control": "private, no-store" } });
}
