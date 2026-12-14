// Makes a misspelled or missing message key a type error.
import type en from "../../messages/en.json";

import type { Locale } from "./config";
import type { formats } from "./formats";

declare module "next-intl" {
  interface AppConfig {
    Locale: Locale;
    Messages: typeof en;
    Formats: typeof formats;
  }
}
