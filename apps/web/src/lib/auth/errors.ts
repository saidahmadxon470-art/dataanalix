/** Why signing in did not finish. Each has a text in messages/*.json under `login.problems`. */
export const SIGN_IN_PROBLEMS = [
  "cancelled",
  "failed",
  "notSetUp",
  "unavailable",
  "invitation",
  "closed",
] as const;
export type SignInProblem = (typeof SIGN_IN_PROBLEMS)[number];

export const isSignInProblem = (value: unknown): value is SignInProblem =>
  SIGN_IN_PROBLEMS.includes(value as SignInProblem);

/** The login page, saying what went wrong. It keeps the page to open once signing in works. */
export const loginWith = (problem: SignInProblem, next: string) =>
  `/login?${new URLSearchParams({ problem, next })}`;

/**
 * What Supabase says when it sends the visitor back without a code. Its own text is never
 * shown: it is in English, and it describes our database.
 */
export function signInProblem(answer: URLSearchParams, inviteOnly: boolean): SignInProblem {
  const code = answer.get("error_code");
  if (code === "signup_disabled") return "closed";
  // Without a code of Supabase's own, this is what Google answered.
  if (answer.get("error") === "access_denied" && !code) return "cancelled";
  // The database refuses an account that is not invited (or when the beta is full). For that
  // Supabase has no code, only these words, which it also uses for any other refusal there.
  const refused = answer.get("error_description") === "Database error saving new user";
  if (refused && inviteOnly) return "invitation";
  return "failed";
}
