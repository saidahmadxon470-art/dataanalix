// @vitest-environment node
import { readdirSync, readFileSync } from "node:fs";

import { createFormatter, createTranslator } from "next-intl";
import { describe, expect, it } from "vitest";

import { DEFAULT_LOCALE, LOCALE_NAMES, LOCALES, negotiateLocale } from "@/i18n/config";
import { formats, TIME_ZONE } from "@/i18n/formats";
import { API_ERRORS, apiErrorKey } from "@/lib/api-errors";
import { fileSize } from "@/lib/format";

import en from "../messages/en.json";
import uz from "../messages/uz.json";

const catalogues = { en, uz };

const flatten = (value: object, prefix = ""): [string, string][] =>
  Object.entries(value).flatMap(([key, v]) =>
    typeof v === "string" ? [[prefix + key, v]] : flatten(v, `${prefix}${key}.`),
  );

/** The names a message expects: {name} and {count, plural, ...}. */
const placeholders = (message: string) =>
  [...new Set([...message.matchAll(/\{(\w+)[,}]/g)].map((m) => m[1]))].sort();

const VALUES = { passed: 1, name: "Aziza", date: "1", count: 2, min: 8, max: 120, version: "1", status: "503", reason: "x", size: "1", percent: "1%", rows: 2, columns: 2, total: "2", number: 1, page: "1", pages: "2", type: "x", value: "x", row: 1, nulls: 1, empties: 1, blanks: 1, duplicates: 1, cells: 1, message: "x", step: "x", column: "x", collapse: "yes", mode: "x", invalid: "x", method: "x", before: "1", after: "2", from: 1, to: 2, datasets: 2, charts: 2, analyses: 2, versions: 2, dataset: "x", project: "x", ms: 5, input: 1, output: 1, conversations: 2, code: "x", n: 1, id: "x", title: "x", source: "x", category: "x", language: "x", reports: 2, email: "a@b.c", used: "1", limit: "2", left: "1", period: "x", word: "x", bot: "@x", written: "x", read: "x", names: "x", label: "x", found: "x", more: 2 };

describe("message files", () => {
  const english = flatten(en);

  it("has one file for every language, and nothing else", () => {
    const files = readdirSync(new URL("../messages", import.meta.url)).sort();
    expect(files).toEqual(LOCALES.map((l) => `${l}.json`).sort());
    expect(Object.keys(LOCALE_NAMES).sort()).toEqual([...LOCALES].sort());
  });

  it.each(LOCALES)("%s has the same keys and placeholders as English, none empty", (locale) => {
    const messages = flatten(catalogues[locale]);
    expect(messages.map(([key]) => key).sort()).toEqual(english.map(([key]) => key).sort());
    const byKey = new Map(messages);
    for (const [key, text] of english) {
      expect(byKey.get(key)!.trim(), key).not.toBe("");
      expect(placeholders(byKey.get(key)!), key).toEqual(placeholders(text));
    }
  });

  it.each(LOCALES)("%s formats every message without an error", (locale) => {
    const t = createTranslator({
      locale,
      messages: catalogues[locale],
      onError: (error) => {
        throw error;
      },
    }) as (key: string, values: object) => string;
    for (const [key] of english) {
      expect(t(key, VALUES), key).not.toMatch(/[{}]/);
    }
  });
});

describe("plurals", () => {
  const rows = (locale: "en" | "uz", count: number) =>
    createTranslator({ locale, messages: catalogues[locale] })("datasets.rows", { count });

  it("follows each language's rules", () => {
    expect(rows("en", 1)).toBe("1 row");
    expect(rows("en", 1234)).toBe("1,234 rows");
    expect(rows("uz", 1)).toBe("1 qator");
    expect(rows("uz", 5)).toBe("5 qator");
  });
});

describe("formatting", () => {
  const format = (locale: "en" | "uz") => createFormatter({ locale, formats, timeZone: TIME_ZONE });
  const plain = (text: string) => text.replace(/\s/g, " "); // Intl uses no-break spaces

  it("uses each language's separators", () => {
    expect(format("en").number(1234567.891, "decimal")).toBe("1,234,567.89");
    expect(plain(format("uz").number(1234567.891, "decimal"))).toBe("1 234 567,89");
  });

  it("formats percentages and money", () => {
    expect(format("en").number(0.256, "percent")).toBe("25.6%");
    expect(format("uz").number(0.256, "percent")).toBe("25,6%");
    expect(format("en").number(9.5, "usd")).toBe("$9.50");
    expect(plain(format("uz").number(1500000, "uzs"))).toContain("1 500 000");
  });

  it("shows dates in Tashkent time", () => {
    const late = new Date("2026-12-13T20:00:00Z"); // already the 14th in Tashkent
    expect(format("en").dateTime(late, "date")).toContain("14");
    expect(format("uz").dateTime(late, "date")).toContain("14");
  });

  it.each(LOCALES)("%s writes file sizes with Latin units", (locale) => {
    const format = createFormatter({ locale, formats, timeZone: TIME_ZONE });
    expect(fileSize(format, 512)).toBe("512 B");
    expect(fileSize(format, 3072)).toBe("3 KB");
    expect(fileSize(format, 5 * 1024 * 1024)).toBe("5 MB");
  });
});

describe("negotiateLocale", () => {
  it.each([
    ["uz-UZ,uz;q=0.9,ru;q=0.8,en;q=0.7", "uz"],
    ["en-US,en;q=0.9", "en"],
    ["ru-RU,ru;q=0.9,uz;q=0.5", "uz"],
    ["en;q=0.3,uz;q=0.9", "uz"],
    ["uz;q=0,en", "en"],
    ["fr-FR", DEFAULT_LOCALE],
    ["*", DEFAULT_LOCALE],
    [null, DEFAULT_LOCALE],
  ])("%s -> %s", (header, expected) => {
    expect(negotiateLocale(header)).toBe(expected);
  });
});

describe("API errors", () => {
  it("has a message for every code the backend sends", () => {
    const backend = readFileSync(
      new URL("../../../services/api/app/errors.py", import.meta.url),
      "utf8",
    );
    const codes = [
      ...backend.matchAll(/(?:status_code, code, message = \d+, |\(\d{3}, |else )"([a-z_]+)"/g),
      ...backend.matchAll(/code = "([a-z_]+)"(?: if)?/g),
      ...backend.matchAll(/error_body\("([a-z_]+)"/g),
      ...backend.matchAll(/"([a-z_]+)": \(\d{3}, /g),
    ].map((m) => m[1]);
    expect(codes).toEqual(expect.arrayContaining(["not_found", "conflict", "validation_error"]));
    for (const code of codes) expect(Object.keys(API_ERRORS), code).toContain(code);
    for (const key of Object.values(API_ERRORS)) expect(Object.keys(en.errors)).toContain(key);
  });

  it("has a message for every limit the API can name", () => {
    const backend = readFileSync(
      new URL("../../../services/api/app/errors.py", import.meta.url),
      "utf8",
    );
    const block = /_LIMITS: dict\[str, str\] = \{([^}]*)\}/.exec(backend)![1];
    const metrics = [...block.matchAll(/"([a-z_]+)":/g)].map((m) => m[1]);
    expect(metrics.length).toBeGreaterThanOrEqual(9);
    for (const metric of [...metrics, "ai_global"]) {
      expect(Object.keys(API_ERRORS), metric).toContain(`limit_${metric}`);
    }
  });

  it("falls back to a general message", () => {
    expect(apiErrorKey("something_new")).toBe("generic");
  });
});

it("sends the browser every text its components ask for", () => {
  const source = new URL("../src/", import.meta.url);
  const read = (file: string) => readFileSync(new URL(file, source), "utf8");
  const sent = /messages=\{\{([^}]*)\}\}/.exec(read("app/layout.tsx"))![1].split(/[,\s]+/);
  const missing = (readdirSync(source, { recursive: true }) as string[])
    .filter((file) => file.endsWith(".tsx"))
    .flatMap((file) => {
      const text = read(file.replaceAll("\\", "/"));
      if (!text.startsWith('"use client"')) return [];
      return [...text.matchAll(/useTranslations\("(\w+)/g)]
        .filter(([, namespace]) => !sent.includes(namespace))
        .map(([, namespace]) => `${file}: ${namespace}`);
    });
  expect(missing).toEqual([]);
});
