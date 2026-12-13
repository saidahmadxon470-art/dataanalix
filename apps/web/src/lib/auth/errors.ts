import type { Dictionary } from "@/lib/i18n/dictionaries";

type ErrorKey = keyof Dictionary["errors"];

const BY_CODE: Record<string, ErrorKey> = {
  invalid_credentials: "invalidCredentials",
  weak_password: "weakPassword",
  same_password: "samePassword",
  over_email_send_rate_limit: "rateLimit",
  over_request_rate_limit: "rateLimit",
  otp_expired: "linkInvalid",
  signup_disabled: "signupDisabled",
  email_address_invalid: "invalidEmail",
  validation_failed: "invalidEmail",
  user_already_exists: "generic",
  reauthentication_needed: "linkInvalid",
};

/** Supabase messages are never shown as they are: they can reveal whether an account exists. */
export function authErrorKey(error: { code?: string; status?: number }): ErrorKey {
  if (error.code && error.code in BY_CODE) return BY_CODE[error.code];
  if (error.status === 429) return "rateLimit";
  // Network failures have no status; 5xx means the auth service is unwell.
  if (!error.status || error.status >= 500) return "unavailable";
  return "generic";
}
