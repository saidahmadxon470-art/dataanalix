"use client";

import type { DashboardPoint } from "@dataanalix/shared-types";

import { Trend } from "./trend";
import { useDeskWords } from "./words";

/** The line of the desk for pages that are made on the server. */
export function Line({ points, period }: { points: DashboardPoint[]; period: string }) {
  return <Trend points={points} period={period} words={useDeskWords()} />;
}
