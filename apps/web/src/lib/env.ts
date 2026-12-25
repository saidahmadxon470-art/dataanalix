import "server-only";

export function supabaseConfig() {
  const url = process.env.SUPABASE_URL;
  const publishableKey = process.env.SUPABASE_PUBLISHABLE_KEY;
  if (!url || !publishableKey) {
    throw new Error("SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY must be set (npm run setup:env).");
  }
  return { url, publishableKey };
}

/** Where browsers reach Supabase. Only inside Docker is that not SUPABASE_URL. */
export const supabasePublicUrl = () => process.env.SUPABASE_PUBLIC_URL || supabaseConfig().url;

export const apiUrl = () => process.env.API_URL || "http://127.0.0.1:8000";

/** Where beta users can write. Optional: without it only the feedback form is offered. */
export function supportEmail(): string | null {
  return process.env.SUPPORT_EMAIL?.trim() || null;
}
