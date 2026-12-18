import { redirect } from "next/navigation";

import { getAccessToken } from "@/lib/auth/session";
import { apiUrl } from "@/lib/env";
import { isUuid } from "@/lib/format";

const PASS_ON = ["content-type", "content-disposition", "cache-control", "x-content-type-options"];

/** A report's PDF or Excel file, for its owner. The API decides who that is. */
export async function GET(request: Request, { params }: RouteContext<"/api/reports/[id]/file">) {
  const token = await getAccessToken(); // sends signed-out visitors to the login page
  const { id } = await params;
  if (!isUuid(id)) redirect("/reports");
  const format = new URL(request.url).searchParams.get("format") === "xlsx" ? "xlsx" : "pdf";

  const response = await fetch(new URL(`/api/v1/reports/${id}/file?format=${format}`, apiUrl()), {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  }).catch(() => null);
  if (!response?.ok) redirect(`/reports/${id}?download=failed`);

  const headers = new Headers();
  for (const name of PASS_ON) {
    const value = response.headers.get(name);
    if (value) headers.set(name, value);
  }
  return new Response(response.body, { headers });
}
