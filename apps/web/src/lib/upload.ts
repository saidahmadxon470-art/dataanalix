/** Quick checks before a file is sent. The API checks the contents and has the last word. */

export const EXTENSIONS = ["csv", "xlsx"] as const;

export function fileFormat(name: string) {
  const extension = name.slice(name.lastIndexOf(".") + 1).toLowerCase();
  return name.includes(".") ? EXTENSIONS.find((known) => known === extension) : undefined;
}

export function fileProblem(file: { name: string; size: number }, maxBytes: number) {
  if (!fileFormat(file.name)) return "unsupportedType" as const;
  if (file.size === 0) return "emptyFile" as const;
  if (file.size > maxBytes) return "fileTooLarge" as const;
  return null;
}
