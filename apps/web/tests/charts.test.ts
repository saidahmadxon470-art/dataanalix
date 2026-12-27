// @vitest-environment node
import * as echarts from "echarts";
import { describe, expect, it, vi } from "vitest";

import { fromConfig, initial, reconcile, toConfig, type Column } from "@/lib/chart-config";
import { draw, LOOKS, type Words } from "@/lib/chart-option";
import type { ChartConfig } from "@dataanalix/shared-types";

const columns: Column[] = [
  { name: "city", type: "text" },
  { name: "sales", type: "integer" },
  { name: "sold_on", type: "date" },
  { name: "cost", type: "decimal" },
];

const words: Words = {
  column: (i) => columns[i].name,
  measure: "Sum of sales",
  empty: "(empty)",
  other: "Other",
  rows: "Rows",
  min: "Min",
  q1: "Q1",
  median: "Median",
  q3: "Q3",
  max: "Max",
  outliers: "Outliers",
  format: String,
};

const HOSTILE = "<img src=x onerror=alert(1)>";
const series = {
  categories: ["Tashkent", HOSTILE, null],
  series: [{ name: null, values: [300, 20, null] }],
  other: 55,
  total_categories: 9,
};
const split = {
  categories: ["2026-01", "2026-02"],
  series: [
    { name: "Bukhara", values: [1, null] },
    { name: "Samarkand", values: [2, 3] },
  ],
  other: null,
  total_categories: 2,
};
const points = {
  total: 6,
  points: ["a", "a", "b", "c", "d", "e"].map((group, i) => ({ row: i + 1, x: i, y: i * 2, group })),
};

/** As typed by hand: the API fills in what is left out. */
const EXAMPLES = [
  [{ type: "bar", x: 0, y: { fn: "sum", column: 1 } }, series],
  [{ type: "hbar", x: 0, y: { fn: "count" } }, series],
  [{ type: "stacked", x: 2, split: 0, y: { fn: "sum", column: 1 } }, split],
  [{ type: "line", x: 2, y: { fn: "mean", column: 1 }, split: 0 }, split],
  [{ type: "area", x: 2, y: { fn: "sum", column: 1 }, split: 0, data_labels: true }, split],
  [{ type: "pie", x: 0, y: { fn: "sum", column: 1 } }, series],
  [{ type: "donut", x: 0, y: { fn: "count" }, data_labels: true }, series],
  [{ type: "scatter", x: 1, y: 3, split: 0 }, points],
  [{ type: "histogram", x: 1 }, { histogram: [{ from: 0, to: 10, count: 4 }] }],
  [
    { type: "box", y: 1, x: 0 },
    {
      boxes: [
        {
          group: "Tashkent",
          count: 9,
          q1: 2,
          median: 3,
          q3: 4,
          whisker_low: 1,
          whisker_high: 6,
          outliers: 1,
          examples: [{ row: 4, value: 40 }],
        },
      ],
    },
  ],
  [
    { type: "heatmap", columns: [1, 3] },
    { columns: [1, 3], pairs: [{ a: 1, b: 3, r: 0.5, n: 9 }] },
  ],
].map(([config, data]) => [config as ChartConfig, data] as const);

function rendered(option: Record<string, unknown>) {
  const chart = echarts.init(null, null, { renderer: "svg", ssr: true, width: 700, height: 420 });
  chart.setOption({ ...option, animation: false });
  const svg = chart.renderToSVGString();
  chart.dispose();
  return svg;
}

describe("drawing a chart", () => {
  it.each(EXAMPLES)("renders %o with the charting library", (config, data) => {
    const complaints = vi.spyOn(console, "warn");
    const failures = vi.spyOn(console, "error");
    const drawing = draw(config, data, words);
    const svg = rendered(drawing.option);

    expect(svg).toContain("<path");
    expect(svg).not.toContain("<img");
    expect(drawing.empty).toBe(false);
    expect(drawing.table.rows.every((row) => row.length === drawing.table.head.length)).toBe(true);
    expect(complaints).not.toHaveBeenCalled();
    expect(failures).not.toHaveBeenCalled();
    complaints.mockRestore();
    failures.mockRestore();
  });

  it("shows exactly the values it was given, and the rest as one bar", () => {
    const drawing = draw(EXAMPLES[0][0], series, words);
    const [bar] = drawing.option.series as { data: unknown[] }[];
    expect(bar.data).toEqual([300, 20, null, { value: 55, itemStyle: { color: LOOKS.light.other } }]);
    expect(drawing.table.rows).toEqual([
      ["Tashkent", "300"],
      [HOSTILE, "20"],
      ["(empty)", "–"],
      ["Other", "55"],
    ]);
  });

  it("writes months by name, with their year where it is needed", () => {
    const period = (code: string, year: boolean) => `${code.slice(5)}${year ? `/${code.slice(0, 4)}` : ""}`;
    const drawn = (...categories: (string | null)[]) => {
      const { option, table } = draw(EXAMPLES[3][0], { ...split, categories }, { ...words, period });
      return [(option.xAxis as { data: string[] }).data, table.rows.map(([name]) => name)];
    };
    expect(drawn("2026-01", "2026-02")).toEqual([["01", "02"], ["01/2026", "02/2026"]]);
    expect(drawn("2025-12", "2026-01")).toEqual([["12/2025", "01/2026"], ["12/2025", "01/2026"]]);
    expect(drawn("2026-01", null)).toEqual([["01", "(empty)"], ["01/2026", "(empty)"]]);
    const share = draw(EXAMPLES[5][0], { ...series, categories: ["2026-01", "2026-02", null] }, { ...words, period });
    expect((share.option.series as { data: { name: string }[] }[])[0].data.map((slice) => slice.name)).toEqual([
      "01", "02", "(empty)", "Other",
    ]);
  });

  it("keeps a scatter plot to three colours and the rest together", () => {
    const drawing = draw(EXAMPLES[7][0], points, words);
    const names = (drawing.option.series as { name: string }[]).map((s) => s.name);
    expect(names).toEqual(["a", "b", "c", "Other"]);
  });

  it("says when there is nothing to draw", () => {
    const nothing = { categories: [], series: [], other: null, total_categories: 0 };
    expect(draw(EXAMPLES[0][0], nothing, words).empty).toBe(true);
    expect(draw(EXAMPLES[5][0], nothing, words).empty).toBe(true);
  });
});

describe("the builder's settings", () => {
  const start = initial(columns);

  it("starts with a chart that can be drawn", () => {
    expect(toConfig(start, columns)).toMatchObject({
      type: "bar",
      x: 0,
      y: { fn: "sum", column: 1 },
    });
  });

  it("starts with the money of sales when the file has it, not with the first numbers", () => {
    expect(toConfig(initial(columns, 0, 3), columns)).toMatchObject({
      x: 0,
      y: { fn: "sum", column: 3 },
    });
  });

  it("only offers choices that suit the chart", () => {
    const line = reconcile({ ...start, type: "line" }, columns);
    expect(line.x).toBe(2); // a date, not the city
    const pie = reconcile({ ...start, type: "pie", fn: "mean" }, columns);
    expect(pie.fn).toBe("count");
    const stacked = reconcile({ ...start, type: "stacked" }, columns);
    expect(stacked.split).not.toBeNull();
    expect(stacked.split).not.toBe(stacked.x);
    const scatter = reconcile({ ...start, type: "scatter" }, columns);
    expect([scatter.x, scatter.y].sort()).toEqual([1, 3]);
  });

  it("does not send a half-typed filter", () => {
    const row = { column: 1, op: "between" as const, value: "5", to: "" };
    expect(toConfig({ ...start, filters: [row] }, columns)).toBeNull();
    expect(toConfig({ ...start, filters: [{ ...row, to: "9" }] }, columns)).toMatchObject({
      filters: [{ column: 1, op: "between", value: ["5", "9"] }],
    });
  });

  it.each(["bar", "line", "stacked", "pie", "scatter", "histogram", "box", "heatmap"] as const)(
    "reopens a saved %s chart as it was",
    (type) => {
      const settings = reconcile(
        { ...start, type, title: "T", filters: [{ column: 0, op: "in", value: "a, b", to: "" }] },
        columns,
      );
      const config = toConfig(settings, columns)!;
      expect(toConfig(fromConfig(config, columns), columns)).toEqual(config);
    },
  );
});
