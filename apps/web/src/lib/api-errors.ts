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
};

/** The API's own English text is never shown; its code picks a translated message. */
export const apiErrorKey = (code: string): ErrorKey => API_ERRORS[code] ?? "generic";
