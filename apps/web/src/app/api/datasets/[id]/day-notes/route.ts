import { forwardChart } from "@/lib/chart-proxy";
import { refuse } from "@/lib/cleaning-proxy";
import { isUuid } from "@/lib/format";

/** What the owner knows of certain days and no file tells. */
export async function PUT(request: Request, { params }: RouteContext<"/api/datasets/[id]/day-notes">) {
  const { id } = await params;
  if (!isUuid(id)) return refuse(404, "not_found");
  return forwardChart(request, `/datasets/${id}/day-notes`, "PUT");
}
