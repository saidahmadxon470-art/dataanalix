import "server-only";

import { api } from "@/lib/api";
import { getAccessToken, getUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/format";

/** Far more than 20 steps over 1000 columns need. */
const MAX_BODY = 200_000;

export const refuse = (status: number, code: string) =>
  Response.json({ error: { code } }, { status });

/** Sends a cleaning request on to the API, which decides whose data it is. */
export async function forwardCleaning(request: Request, id: string, path: "" | "/preview") {
  // Only this site's own pages may act with the visitor's cookie.
  const site = request.headers.get("sec-fetch-site");
  if (site && site !== "same-origin") return refuse(403, "forbidden");
  if (!(await getUser())) return refuse(401, "unauthorized");
  if (!isUuid(id)) return refuse(404, "not_found");

  const text = await request.text();
  let body: unknown;
  try {
    body = text.length <= MAX_BODY ? JSON.parse(text) : undefined;
  } catch {
    body = undefined;
  }
  if (!body) return refuse(422, "validation_error");

  const result = await api<unknown>(`/datasets/${id}/cleaning${path}`, {
    method: "POST",
    body,
    token: await getAccessToken(),
    timeout: 120_000, // a large file is rewritten
  });
  if (!result.ok) return refuse(result.status, result.code);
  return Response.json(result.data, {
    status: path ? 200 : 201,
    headers: { "Cache-Control": "private, no-store" },
  });
}
