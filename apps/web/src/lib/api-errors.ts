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
  clean_bad_column: "cleanBadColumn",
  clean_wrong_type: "cleanWrongType",
  clean_bad_value: "cleanBadValue",
  clean_no_change: "cleanNoChange",
  clean_empty_result: "cleanEmptyResult",
  clean_too_large: "cleanTooLarge",
  clean_stale: "cleanStale",
  clean_busy: "cleanBusy",
  analysis_bad_column: "analysisBadColumn",
  analysis_wrong_type: "analysisWrongType",
  analysis_bad_filter: "analysisBadFilter",
  analysis_bad_parameter: "analysisBadParameter",
  analysis_too_many_groups: "analysisTooManyGroups",
  analysis_too_large: "analysisTooLarge",
  analysis_timeout: "analysisTimeout",
  analysis_failed: "analysisFailed",
  analysis_busy: "analysisBusy",
  chart_needs_order: "chartNeedsOrder",
  chart_needs_split: "chartNeedsSplit",
  chart_not_additive: "chartNotAdditive",
  chart_negative_values: "chartNegativeValues",
  chart_not_ready: "chartNotReady",
  chart_unreadable_file: "chartUnreadableFile",
};

/** The API's own English text is never shown; its code picks a translated message. */
export const apiErrorKey = (code: string): ErrorKey => API_ERRORS[code] ?? "generic";
