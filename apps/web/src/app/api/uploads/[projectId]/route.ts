import { getAccessToken, getUser } from "@/lib/auth/session";
import { apiUrl } from "@/lib/env";
import { isUuid } from "@/lib/format";

const refuse = (status: number, code: string) => Response.json({ error: { code } }, { status });

/**
 * Passes a file on to the API as it arrives, so the access token stays on the server and the
 * file is never held in memory. Cancelling in the browser cancels the request to the API.
 */
export async function POST(request: Request, { params }: RouteContext<"/api/uploads/[projectId]">) {
  // Only this site's own pages may upload with the visitor's cookie.
  const site = request.headers.get("sec-fetch-site");
  if (site && site !== "same-origin") return refuse(403, "forbidden");
  if (!(await getUser())) return refuse(401, "unauthorized");

  const { projectId } = await params;
  if (!isUuid(projectId)) return refuse(404, "not_found");
  const name = request.headers.get("x-file-name");
  const length = request.headers.get("content-length");
  if (!name || !request.body) return refuse(422, "validation_error");

  const init: RequestInit & { duplex: "half" } = {
    method: "POST",
    headers: {
      Authorization: `Bearer ${await getAccessToken()}`,
      "Content-Type": request.headers.get("content-type") ?? "application/octet-stream",
      "X-File-Name": name,
      ...(length && { "Content-Length": length }),
    },
    body: request.body,
    duplex: "half",
    cache: "no-store",
    signal: request.signal,
  };
  try {
    const response = await fetch(new URL(`/api/v1/projects/${projectId}/uploads`, apiUrl()), init);
    return Response.json(await response.json(), { status: response.status });
  } catch {
    return refuse(503, "service_unavailable");
  }
}
