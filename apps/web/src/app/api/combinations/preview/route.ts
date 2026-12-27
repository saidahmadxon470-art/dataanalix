import { forwardChart } from "@/lib/chart-proxy";

/** What several files would be as one. Nothing is saved. */
export const POST = (request: Request) => forwardChart(request, "/combinations/preview", "POST");
