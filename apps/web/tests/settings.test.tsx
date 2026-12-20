import { cleanup, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { NotificationForm } from "@/components/notification-form";
import { isTheme, THEMES } from "@/lib/theme";
import { API_ERRORS } from "@/lib/api-errors";

import en from "../messages/en.json";
import uz from "../messages/uz.json";

vi.mock("@/actions/account", () => ({ updateNotifications: vi.fn() }));
afterEach(cleanup);

const shown = (locale: "en" | "uz", props = { product: false, usage: true }) => {
  const messages = locale === "en" ? en : uz;
  render(
    <NextIntlClientProvider
      locale={locale}
      messages={{ settings: messages.settings, messages: messages.messages, errors: messages.errors, validation: messages.validation }}
    >
      <NotificationForm {...props} />
    </NextIntlClientProvider>,
  );
};

describe("notification preferences", () => {
  it("shows the saved choices, with security notices always on", () => {
    shown("en", { product: true, usage: false });
    const box = (name: RegExp) => screen.getByRole("checkbox", { name }) as HTMLInputElement;
    expect(box(/Product updates/).checked).toBe(true);
    expect(box(/Usage and limit notices/).checked).toBe(false);
    const security = box(/Account and security notices/);
    expect(security.checked).toBe(true);
    expect(security.disabled).toBe(true);
  });

  it("says plainly that nothing is sent yet, in both languages", () => {
    shown("en");
    expect(screen.getByTestId("no-delivery").textContent).toMatch(/No notifications are sent yet/);
    cleanup();
    shown("uz");
    expect(screen.getByTestId("no-delivery").textContent).toMatch(/hech qanday bildirishnoma yuborilmaydi/);
  });
});

describe("themes", () => {
  it("are system, light and dark, and nothing else", () => {
    expect([...THEMES]).toEqual(["system", "light", "dark"]);
    expect(isTheme("dark")).toBe(true);
    expect(isTheme("neon")).toBe(false);
    expect(isTheme(undefined)).toBe(false);
  });

  it("have a name in both languages", () => {
    for (const messages of [en, uz]) {
      for (const theme of THEMES) expect(messages.settings.themes[theme]).toBeTruthy();
    }
  });
});

describe("settings errors and events", () => {
  it("map every new API code to a message in both languages", () => {
    for (const code of ["avatar_too_large", "avatar_type", "avatar_empty", "confirm_mismatch", "deletion_incomplete"]) {
      const key = API_ERRORS[code];
      expect(key, code).toBeTruthy();
      expect((en.errors as Record<string, string>)[key], code).toBeTruthy();
      expect((uz.errors as Record<string, string>)[key], code).toBeTruthy();
    }
  });

  it("name every account event in both languages", () => {
    for (const event of ["password_change_requested", "other_sessions_signed_out", "avatar_changed", "avatar_removed", "account_deleted"]) {
      expect((en.settings.events as Record<string, string>)[event]).toBeTruthy();
      expect((uz.settings.events as Record<string, string>)[event]).toBeTruthy();
    }
  });
});
