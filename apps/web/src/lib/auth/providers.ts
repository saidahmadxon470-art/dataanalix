/** The ways to sign in, in the order the login page shows them. There is no password. */
export const PROVIDERS = {
  google: { id: "google", name: "Google" },
  // Supabase cannot sign people in with a Telegram code. Its "Keycloak" provider asks our own API
  // who it is (docs/auth.md), so that is the name it stores.
  telegram: { id: "keycloak", name: "Telegram" },
} as const;

export type Provider = keyof typeof PROVIDERS;
export const PROVIDER_KEYS = Object.keys(PROVIDERS) as Provider[];

/**
 * The ways an account signs in, from what Supabase stores. An account from before there were
 * only these two also has "email"; its password no longer works, so it is left out.
 */
export const providerNames = (stored: string[]) =>
  Object.values(PROVIDERS)
    .filter(({ id }) => stored.includes(id))
    .map(({ name }) => name)
    .join(", ");
