import type { ReactNode } from "react";

import { api } from "@/lib/api";
import { apiErrorKey } from "@/lib/api-errors";
import type { DeskQuery } from "@/lib/desk";
import type { Dashboard } from "@dataanalix/shared-types";

import { Desk } from "./desk";

/** The desk with its first answer already in the page. What is still being read, it asks for. */
export async function FirstDesk({
  dataset,
  query,
  mode,
  aside,
}: {
  dataset: { id: string; name: string };
  query: DeskQuery;
  mode: "home" | "full";
  aside?: ReactNode;
}) {
  const first = await api<Dashboard>(`/datasets/${dataset.id}/dashboard`, {
    method: "POST",
    body: query,
    timeout: 60_000,
  });
  return (
    <Desk
      dataset={{ id: dataset.id, name: dataset.name }}
      first={first.ok ? first.data : null}
      problem={first.ok ? null : apiErrorKey(first.code)}
      query={query}
      mode={mode}
      aside={aside}
    />
  );
}
