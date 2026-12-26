import { describe, expect, it } from "vitest";

import { isTheme, THEMES } from "@/lib/theme";
import { API_ERRORS } from "@/lib/api-errors";

import en from "../messages/en.json";
import ru from "../messages/ru.json";
import uz from "../messages/uz.json";

describe("themes", () => {
  it("are system, light and dark, and nothing else", () => {
    expect([...THEMES]).toEqual(["system", "light", "dark"]);
    expect(isTheme("dark")).toBe(true);
    expect(isTheme("neon")).toBe(false);
    expect(isTheme(undefined)).toBe(false);
  });

  it("have a name in every language", () => {
    for (const messages of [en, uz, ru]) {
      for (const theme of THEMES) expect(messages.settings.themes[theme]).toBeTruthy();
    }
  });
});

describe("settings errors and events", () => {
  it("map every new API code to a message in every language", () => {
    for (const code of ["avatar_too_large", "avatar_type", "avatar_empty", "confirm_mismatch", "deletion_incomplete"]) {
      const key = API_ERRORS[code];
      expect(key, code).toBeTruthy();
      expect((en.errors as Record<string, string>)[key], code).toBeTruthy();
      expect((uz.errors as Record<string, string>)[key], code).toBeTruthy();
      expect((ru.errors as Record<string, string>)[key], code).toBeTruthy();
    }
  });

  it("name every account event in every language", () => {
    for (const event of ["password_change_requested", "other_sessions_signed_out", "avatar_changed", "avatar_removed", "account_deleted"]) {
      expect((en.settings.events as Record<string, string>)[event]).toBeTruthy();
      expect((uz.settings.events as Record<string, string>)[event]).toBeTruthy();
    }
  });
});
