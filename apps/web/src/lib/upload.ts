/** Quick checks before a file is sent. The API checks the contents and has the last word. */

export const EXTENSIONS = ["csv", "xlsx"] as const;

export function fileFormat(name: string) {
  const extension = name.slice(name.lastIndexOf(".") + 1).toLowerCase();
  return name.includes(".") ? EXTENSIONS.find((known) => known === extension) : undefined;
}

/** The largest CSV file that is taken: it is sent compressed. The API unpacks no more. */
export const MAX_CSV_BYTES = 100 * 1024 * 1024;

/** How large a file of this name may be. Only a CSV file can be made smaller on the way. */
export function largest(name: string, maxBytes: number) {
  const shrinks = fileFormat(name) === "csv" && typeof CompressionStream !== "undefined";
  return shrinks ? Math.max(maxBytes, MAX_CSV_BYTES) : maxBytes;
}

export function fileProblem(file: { name: string; size: number }, maxBytes: number) {
  if (!fileFormat(file.name)) return "unsupportedType" as const;
  if (file.size === 0) return "emptyFile" as const;
  if (file.size > largest(file.name, maxBytes)) return "fileTooLarge" as const;
  return null;
}
