import { cleanup, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it } from "vitest";

import { ApiStatus } from "@/components/api-status";
import type { ApiHealth } from "@/lib/api-health";

import en from "../messages/en.json";
import uz from "../messages/uz.json";

afterEach(cleanup);

const status = (health: ApiHealth | null, locale: "en" | "uz" = "en") => {
  render(
    <NextIntlClientProvider locale={locale} messages={{ en, uz }[locale]} timeZone="Asia/Tashkent">
      <ApiStatus health={health} />
    </NextIntlClientProvider>,
  );
  return screen.getByRole("status").textContent;
};

describe("ApiStatus", () => {
  it("does not call an API offline that has not answered yet", () => {
    expect(status(null)).toBe("Checking the API…");
  });

  it("shows the version when the API is online", () => {
    expect(status({ reachable: true, version: "0.1.0" })).toBe("API online (version 0.1.0)");
  });

  it("shows the reason when the API is offline", () => {
    expect(status({ reachable: false, reason: "unreachable" })).toBe(
      "API offline: the API could not be reached",
    );
  });

  it("explains the failure in Uzbek", () => {
    expect(status({ reachable: false, reason: "http", status: 503 }, "uz")).toBe(
      "API ishlamayapti: API HTTP 503 javobini qaytardi",
    );
  });
});
