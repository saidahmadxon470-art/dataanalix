import { forwardChart } from "@/lib/chart-proxy";
import { refuse } from "@/lib/cleaning-proxy";
import { isUuid } from "@/lib/format";

export async function PATCH(request: Request, { params }: RouteContext<"/api/charts/[id]">) {
  const { id } = await params;
  if (!isUuid(id)) return refuse(404, "not_found");
  return forwardChart(request, `/charts/${id}`, "PATCH");
}
