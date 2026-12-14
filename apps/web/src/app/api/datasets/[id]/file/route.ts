import { redirect } from "next/navigation";

import { getAccessToken } from "@/lib/auth/session";
import { apiUrl } from "@/lib/env";
import { isUuid } from "@/lib/format";

const PASS_ON = ["content-type", "content-disposition", "cache-control", "x-content-type-options"];

/** The original file, for its owner. The API decides who that is. */
export async function GET(_: Request, { params }: RouteContext<"/api/datasets/[id]/file">) {
  const token = await getAccessToken(); // sends signed-out visitors to the login page
  const { id } = await params;
  if (!isUuid(id)) redirect("/datasets");

  const response = await fetch(new URL(`/api/v1/datasets/${id}/file`, apiUrl()), {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  }).catch(() => null);
  if (!response?.ok) redirect(`/datasets/${id}?download=failed`);

  const headers = new Headers();
  for (const name of PASS_ON) {
    const value = response.headers.get(name);
    if (value) headers.set(name, value);
  }
  return new Response(response.body, { headers });
}
