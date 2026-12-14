import type en from "../../messages/en.json";

import type { ErrorKey } from "@/lib/api-errors";

export type FormState = {
  /** Message keys, not text, so the form follows a change of language. */
  error?: ErrorKey;
  message?: keyof (typeof en)["messages"];
  /** What the user typed (never passwords), so a failed form keeps its content. */
  values?: Record<string, string>;
};
