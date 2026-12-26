import { forwardChart } from "@/lib/chart-proxy";
import { refuse } from "@/lib/cleaning-proxy";
import { isUuid } from "@/lib/format";

/** The figures, charts and findings of a file, for a time and for what was clicked on. */
export async function POST(request: Request, { params }: RouteContext<"/api/datasets/[id]/dashboard">) {
  const { id } = await params;
  if (!isUuid(id)) return refuse(404, "not_found");
  return forwardChart(request, `/datasets/${id}/dashboard`, "POST");
}
