import "server-only";

import { api } from "@/lib/api";
import { getAccessToken, getUser } from "@/lib/auth/session";
import { refuse } from "@/lib/cleaning-proxy";

/** Room for ten filters with long lists of values. */
const MAX_BODY = 200_000;

/** Sends a chart request on to the API, which checks it and decides whose data it is. */
export async function forwardChart(
  request: Request,
  path: string,
  method: "POST" | "PUT" | "PATCH",
  status = 200,
) {
  // Only this site's own pages may act with the visitor's cookie.
  const site = request.headers.get("sec-fetch-site");
  if (site && site !== "same-origin") return refuse(403, "forbidden");
  if (!(await getUser())) return refuse(401, "unauthorized");

  const text = await request.text();
  let body: unknown;
  try {
    body = text.length <= MAX_BODY ? JSON.parse(text) : undefined;
  } catch {
    body = undefined;
  }
  if (!body) return refuse(422, "validation_error");

  const result = await api<unknown>(path, {
    method,
    body,
    token: await getAccessToken(),
    timeout: 90_000, // the API stops an analysis after 60 seconds
  });
  if (!result.ok) return refuse(result.status, result.code);
  return Response.json(result.data, { status, headers: { "Cache-Control": "private, no-store" } });
}
