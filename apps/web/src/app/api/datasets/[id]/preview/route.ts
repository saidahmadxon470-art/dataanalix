import { api } from "@/lib/api";
import { getUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";
import type { Preview } from "@dataanalix/shared-types";

const PARAMETERS = ["page", "limit", "search", "sort", "order", "sheet"];

const refuse = (status: number, code: string) => Response.json({ error: { code } }, { status });

/** One page of a dataset for the viewer. The API decides whose data it is. */
export async function GET(request: Request, { params }: RouteContext<"/api/datasets/[id]/preview">) {
  if (!(await getUser())) return refuse(401, "unauthorized");
  const { id } = await params;
  if (!isUuid(id)) return refuse(404, "not_found");

  const asked = new URL(request.url).searchParams;
  const query = new URLSearchParams();
  for (const name of PARAMETERS) {
    const value = asked.get(name);
    if (value !== null) query.set(name, value);
  }
  // Sorting a very large file takes longer than an ordinary request.
  const result = await api<Preview>(`/datasets/${id}/preview?${query}`, { timeout: 60_000 });
  if (!result.ok) return refuse(result.status, result.code);
  return Response.json(result.data, { headers: { "Cache-Control": "private, no-store" } });
}
