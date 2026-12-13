export type FormState = {
  error?: string;
  message?: string;
  /** What the user typed (never passwords), so a failed form keeps its content. */
  values?: Record<string, string>;
};
