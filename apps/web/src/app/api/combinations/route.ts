import { forwardChart } from "@/lib/chart-proxy";

/** Saves several files as one new one. */
export const POST = (request: Request) => forwardChart(request, "/combinations", "POST", 201);
