import { connection } from "next/server";

/** Liveness of the web server only. It deliberately does not depend on the API. */
export async function GET() {
  await connection();
  return Response.json({ status: "ok", service: "dataanalix-web" });
}
