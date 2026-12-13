import type { Dictionary } from "@/lib/i18n/dictionaries";

type ErrorKey = keyof Dictionary["errors"];

export const MIN_PASSWORD = 8;

export const field = (form: FormData, name: string) => {
  const value = form.get(name);
  return typeof value === "string" ? value : "";
};

export const emailProblem = (email: string): ErrorKey | null =>
  /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) && email.length <= 254 ? null : "invalidEmail";

export function passwordProblem(password: string, confirmation: string): ErrorKey | null {
  if (password.length < MIN_PASSWORD) return "passwordShort";
  // bcrypt, used by Supabase Auth, ignores everything after 72 bytes.
  if (new TextEncoder().encode(password).length > 72) return "passwordLong";
  return password === confirmation ? null : "passwordMismatch";
}

export const nameProblem = (name: string): ErrorKey | null =>
  name.length >= 1 && name.length <= 120 ? null : "invalidName";
