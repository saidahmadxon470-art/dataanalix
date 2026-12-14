import { forwardChart } from "@/lib/chart-proxy";
import { refuse } from "@/lib/cleaning-proxy";
import { isUuid } from "@/lib/format";

export async function POST(request: Request, { params }: RouteContext<"/api/datasets/[id]/charts">) {
  const { id } = await params;
  if (!isUuid(id)) return refuse(404, "not_found");
  return forwardChart(request, `/datasets/${id}/charts`, "POST", 201);
}
