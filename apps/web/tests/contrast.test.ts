import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

import { describe, expect, it } from "vitest";

import { LOOKS } from "@/lib/chart-option";

/**
 * Text must be readable on glass wherever the picture behind it happens to be, and the colours of
 * a chart must stay apart for readers who see fewer colours. Both are counted here from the style
 * sheet itself, so a token cannot be changed into something that is hard to read.
 */
type Rgb = [number, number, number]; // 0 to 1, as written (not linear)
type Paint = { rgb: Rgb; alpha: number };

const css = readFileSync("src/app/globals.css", "utf8");
const tailwind = readFileSync(createRequire(import.meta.url).resolve("tailwindcss/theme.css"), "utf8");

/** The darkest place of abr-light.webp and the lightest one of abr-dark.webp, by luminance. */
const LIGHT_PICTURE: Rgb = [199 / 255, 206 / 255, 245 / 255];
const DARK_PICTURE: Rgb = [17 / 255, 57 / 255, 64 / 255];

const toLinear = (c: number) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4);
const fromLinear = (c: number) => {
  const clear = Math.min(1, Math.max(0, c));
  return clear <= 0.0031308 ? clear * 12.92 : 1.055 * clear ** (1 / 2.4) - 0.055;
};

function parse(colour: string): Paint {
  const hex = /^#([0-9a-f]{6})$/i.exec(colour);
  if (hex) {
    const rgb = [0, 2, 4].map((at) => parseInt(hex[1].slice(at, at + 2), 16) / 255) as Rgb;
    return { rgb, alpha: 1 };
  }
  const rgb = /^rgb\((\d+) (\d+) (\d+)(?: \/ ([\d.]+))?\)$/.exec(colour);
  if (rgb) return { rgb: rgb.slice(1, 4).map((c) => Number(c) / 255) as Rgb, alpha: Number(rgb[4] ?? 1) };
  const oklch = /^oklch\(([\d.]+)% ([\d.]+) ([\d.]+)\)$/.exec(colour);
  if (!oklch) throw new Error(`cannot read the colour ${colour}`);
  const [light, chroma, hue] = oklch.slice(1).map(Number);
  const [a, b] = [Math.cos, Math.sin].map((f) => chroma * f((hue * Math.PI) / 180));
  const [l, m, s] = [
    light / 100 + 0.3963377774 * a + 0.2158037573 * b,
    light / 100 - 0.1055613458 * a - 0.0638541728 * b,
    light / 100 - 0.0894841775 * a - 1.291485548 * b,
  ].map((c) => c ** 3);
  return {
    rgb: [
      4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
    ].map(fromLinear) as Rgb,
    alpha: 1,
  };
}

/** What is seen when a colour that lets light through lies on another one. */
const over = (top: Paint, below: Rgb): Rgb =>
  top.rgb.map((c, n) => c * top.alpha + below[n] * (1 - top.alpha)) as Rgb;
const luminance = (rgb: Rgb) => {
  const [r, g, b] = rgb.map(toLinear);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
function contrast(a: Rgb, b: Rgb) {
  const [high, low] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (high + 0.05) / (low + 0.05);
}

/** The part of the style sheet between a heading and its closing bracket. */
function block(text: string, heading: string) {
  const start = text.indexOf("{", text.indexOf(heading)) + 1;
  let depth = 1;
  let end = start;
  while (depth) depth += { "{": 1, "}": -1 }[text[end++]] ?? 0;
  return text.slice(start, end - 1);
}
const tokens = (text: string) =>
  Object.fromEntries(
    [...text.matchAll(/--color-([a-z0-9-]+):\s*([^;]+);/g)].map(([, name, value]) => [name, value]),
  );
/** Colours of classes that a theme replaces: `.text-red-700 { color: … }`. */
const replaced = (text: string, theme: string) =>
  Object.fromEntries(
    [...text.matchAll(new RegExp(`((?:html\\[data-theme="${theme}"\\] [^,{]+,?\\s*)+)\\{ [a-z-]+: (#[0-9a-f]{6}); \\}`, "g"))]
      .flatMap(([, heads, value]) =>
        [...heads.matchAll(/\.((?:text|bg|border)-[a-z]+-\d+)/g)].map(([, name]) => [name, value] as const),
      ),
  );

const light: Record<string, string> = { ...tokens(tailwind), ...tokens(block(css, "@theme")) };
const darkBlock = block(css, 'html[data-theme="dark"] {');
const dark: Record<string, string> = { ...light, ...tokens(darkBlock) };
const darkClasses = replaced(css, "dark");

const TEXTS = [
  "ink", "muted", "brand-600", "brand-700", "good", "bad", "red-700", "red-800", "amber-800",
  "amber-900", "green-800",
];
/** Tinted boxes and the text that is written in them. */
const BOXES: Record<string, string[]> = {
  "brand-50": ["ink", "muted", "brand-700"],
  "red-50": ["ink", "red-700", "red-800", "red-900"],
  "amber-50": ["ink", "amber-800", "amber-900"],
  "green-50": ["ink", "green-800"],
};

describe.each([
  ["light", light, {} as Record<string, string>, LIGHT_PICTURE],
  ["dark", dark, darkClasses, DARK_PICTURE],
] as const)("text in the %s theme", (_, theme, classes, picture) => {
  const text = (name: string) => parse(classes[`text-${name}`] ?? theme[name]).rgb;
  const back = (name: string) => over(parse(classes[`bg-${name}`] ?? theme[name]), picture);

  it.each(TEXTS)("%s is readable on glass, on bars and on plain surfaces", (name) => {
    for (const surface of ["surface", "bar", "canvas", "solid"]) {
      expect(contrast(text(name), back(surface)), `${name} on ${surface}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it.each(Object.entries(BOXES))("what is written in a box of %s is readable", (box, names) => {
    for (const name of names) {
      expect(contrast(text(name), back(box)), `${name} on ${box}`).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("white is readable on the main button, and a field's border can be seen", () => {
    for (const name of ["brand-600", "brand-700"]) {
      expect(contrast([1, 1, 1], parse(theme[name]).rgb), name).toBeGreaterThanOrEqual(4.5);
    }
    expect(contrast(parse(theme.field).rgb, back("solid"))).toBeGreaterThanOrEqual(3);
  });
});

it("a device's own dark theme is the same as the chosen one", () => {
  const system = block(css, "@media (prefers-color-scheme: dark)");
  expect(tokens(block(system, 'html[data-theme="system"] {'))).toEqual(tokens(darkBlock));
  expect(replaced(system, "system")).toEqual(darkClasses);
  expect(Object.keys(darkClasses).length).toBeGreaterThan(10);
});

/** How a colour looks to someone without one kind of cone (Machado and others, 2009). */
const EYES = {
  normal: [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
  protan: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  deutan: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.01182, 0.04294, 0.968881]],
  tritan: [[1.255528, -0.076749, -0.178779], [-0.078411, 0.930809, 0.147602], [0.004733, 0.691367, 0.3039]],
};
type Eye = keyof typeof EYES;

/** The distance between two colours as an eye sees them, in OKLab times 100. */
function apart(a: string, b: string, eye: Eye) {
  const [x, y] = [a, b].map((colour) => {
    const c = parse(colour).rgb.map(toLinear);
    const [r, g, bl] = EYES[eye].map((row) => Math.min(1, Math.max(0, row[0] * c[0] + row[1] * c[1] + row[2] * c[2])));
    const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * bl);
    const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * bl);
    const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * bl);
    return [
      0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
      1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s,
    ];
  });
  return 100 * Math.hypot(...x.map((c, n) => c - y[n]));
}

describe.each(["light", "dark"] as const)("colours of a chart, %s", (look) => {
  const { palette, surface } = LOOKS[look];

  it("stand out from what they are drawn on", () => {
    for (const colour of palette) {
      expect(contrast(parse(colour).rgb, parse(surface).rgb), colour).toBeGreaterThanOrEqual(3);
    }
  });

  it.each(["normal", "protan", "deutan", "tritan"] as const)("neighbours stay apart for %s eyes", (eye) => {
    const least = eye === "normal" ? 15 : 8;
    palette.slice(1).forEach((colour, n) => {
      expect(apart(palette[n], colour, eye), `${palette[n]} beside ${colour}`).toBeGreaterThanOrEqual(least);
    });
  });

  it("starts with the colour of the desk's own marks, on the desk's own surface", () => {
    const theme = look === "light" ? light : dark;
    expect(palette[0]).toBe(theme.mark);
    expect(surface).toBe(theme.solid);
  });
});
