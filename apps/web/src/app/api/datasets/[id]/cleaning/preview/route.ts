import { forwardCleaning } from "@/lib/cleaning-proxy";

export async function POST(
  request: Request,
  { params }: RouteContext<"/api/datasets/[id]/cleaning/preview">,
) {
  return forwardCleaning(request, (await params).id, "/preview");
}
