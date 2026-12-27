// @vitest-environment node
import { readdirSync, readFileSync } from "node:fs";

import { createFormatter, createTranslator } from "next-intl";
import { describe, expect, it } from "vitest";

import {
  DEFAULT_LOCALE,
  LOCALE_NAMES,
  LOCALES,
  negotiateLocale,
  type Locale,
} from "@/i18n/config";
import { formats, TIME_ZONE } from "@/i18n/formats";
import { API_ERRORS, apiErrorKey } from "@/lib/api-errors";
import { fileSize } from "@/lib/format";

import en from "../messages/en.json";
import ru from "../messages/ru.json";
import uz from "../messages/uz.json";

const catalogues = { en, uz, ru };

const flatten = (value: object, prefix = ""): [string, string][] =>
  Object.entries(value).flatMap(([key, v]) =>
    typeof v === "string" ? [[prefix + key, v]] : flatten(v, `${prefix}${key}.`),
  );

/** The names a message expects: {name} and {count, plural, ...}. */
const placeholders = (message: string) =>
  [
    ...new Set(
      // A word right after a plural form ("=0 {Empty}") is text, not a name.
      [...message.matchAll(/(?<!(?:=\d+|zero|one|two|few|many|other) )\{(\w+)[,}]/g)].map((m) => m[1]),
    ),
  ].sort();

const texts = flatten(en).map(([, text]) => text);
const counted = new Set(
  texts.flatMap((text) => [...text.matchAll(/\{(\w+), (?:plural|number)/g)].map((m) => m[1])),
);
/** Something for every name that a message expects: a number where it is counted. */
const VALUES = Object.fromEntries(
  texts.flatMap(placeholders).map((name) => [name, counted.has(name) ? 2 : "x"]),
);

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
  const files = (locale: Locale, count: number) =>
    createTranslator({ locale, messages: catalogues[locale] })("projects.datasetCount", { count });

  it("follows each language's rules", () => {
    expect([1, 2].map((n) => files("en", n))).toEqual(["1 file", "2 files"]);
    expect([1, 5].map((n) => files("uz", n))).toEqual(["1 ta fayl", "5 ta fayl"]);
    expect([1, 3, 5, 21].map((n) => files("ru", n))).toEqual([
      "1 файл",
      "3 файла",
      "5 файлов",
      "21 файл",
    ]);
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

  it.each([
    ["en", "512 B", "3 KB", "1.5 MB"],
    ["uz", "512 B", "3 KB", "1,5 MB"],
    ["ru", "512 Б", "3 КБ", "1,5 МБ"],
  ] as const)("%s writes file sizes with units of its own alphabet", (locale, ...sizes) => {
    const format = createFormatter({ locale, formats, timeZone: TIME_ZONE });
    expect([512, 3072, 1.5 * 1024 * 1024].map((n) => fileSize(format, n, locale))).toEqual(sizes);
  });
});

describe("negotiateLocale", () => {
  it.each([
    ["uz-UZ,uz;q=0.9,ru;q=0.8,en;q=0.7", "uz"],
    ["en-US,en;q=0.9", "en"],
    ["ru-RU,ru;q=0.9,uz;q=0.5", "ru"],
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
