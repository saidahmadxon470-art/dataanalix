import type { ErrorKey } from "@/lib/api-errors";

export const MAX_NAME = 120;

export const field = (form: FormData, name: string) => {
  const value = form.get(name);
  return typeof value === "string" ? value : "";
};

export const nameProblem = (name: string): ErrorKey | null =>
  name.length >= 1 && name.length <= MAX_NAME ? null : "invalidName";
