import type en from "../../messages/en.json";

export type ErrorKey = keyof (typeof en)["errors"];

/** One entry for every `code` the API can send (services/api/app/errors.py). */
export const API_ERRORS: Record<string, ErrorKey> = {
  unauthorized: "sessionExpired",
  forbidden: "forbidden",
  not_found: "notFound",
  conflict: "conflict",
  invalid_value: "invalidValue",
  validation_error: "invalidValue",
  service_unavailable: "unavailable",
  internal_error: "generic",
  http_error: "generic",
  unsupported_type: "unsupportedType",
  file_too_large: "fileTooLarge",
  empty_file: "emptyFile",
  not_utf8: "notUtf8",
  malformed_csv: "malformedCsv",
  invalid_xlsx: "invalidXlsx",
  protected_workbook: "protectedWorkbook",
  unsafe_workbook: "unsafeWorkbook",
  archive_too_large: "archiveTooLarge",
  too_many_columns: "tooManyColumns",
  quota_exceeded: "quotaExceeded",
  upload_busy: "uploadBusy",
};

/** The API's own English text is never shown; its code picks a translated message. */
export const apiErrorKey = (code: string): ErrorKey => API_ERRORS[code] ?? "generic";
