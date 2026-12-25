/**
 * The builder's settings, and the chart they describe. Only choices that can make a sensible
 * chart are offered; the API checks them again against the data.
 */
import type { ChartConfig } from "@dataanalix/shared-types";

export type Column = { name: string; type: string };
export type ChartType = ChartConfig["type"];
export type Fn = "count" | "unique" | "sum" | "mean" | "median" | "min" | "max";
export type Period = "day" | "week" | "month" | "quarter" | "year";
export type FilterOp =
  | "eq" | "ne" | "contains" | "in" | "gt" | "gte" | "lt" | "lte" | "between"
  | "is_missing" | "not_missing";
export type FilterRow = { column: number; op: FilterOp; value: string; to: string };

export type Settings = {
  type: ChartType;
  sheet: number;
  x: number | null;
  y: number | null;
  fn: Fn;
  split: number | null;
  period: Period;
  order: "value" | "category";
  limit: number;
  bins: number | null;
  method: "pearson" | "spearman";
  columns: number[];
  filters: FilterRow[];
  title: string;
  xLabel: string;
  yLabel: string;
  legend: boolean;
  dataLabels: boolean;
};

export const TYPES: ChartType[] = [
  "bar", "hbar", "stacked", "line", "area", "pie", "donut", "scatter", "histogram", "box", "heatmap",
];
export const FILTER_OPS: FilterOp[] = [
  "eq", "ne", "contains", "in", "gt", "gte", "lt", "lte", "between", "is_missing", "not_missing",
];

export const isNumber = (column: Column) => column.type === "integer" || column.type === "decimal";
export const isDate = (column: Column) => column.type === "date" || column.type === "datetime";

const where = (columns: Column[], test: (column: Column, index: number) => boolean) =>
  columns.flatMap((column, index) => (test(column, index) ? [index] : []));

export const isLine = (type: ChartType) => type === "line" || type === "area";
export const isShare = (type: ChartType) => type === "pie" || type === "donut";
export const isSeries = (type: ChartType) =>
  type === "bar" || type === "hbar" || type === "stacked" || isLine(type) || isShare(type);

/** Which columns each setting may use, and which functions. */
export function choices(settings: Settings, columns: Column[]) {
  const all = where(columns, () => true);
  const numbers = where(columns, isNumber);
  const type = settings.type;
  const x =
    type === "scatter" || type === "histogram"
      ? numbers
      : isLine(type)
        ? where(columns, (c) => isNumber(c) || isDate(c))
        : all;
  const additive: Fn[] = ["count", "sum"];
  const every: Fn[] = ["count", "sum", "mean", "median", "min", "max", "unique"];
  const mustAdd =
    isShare(type) || type === "stacked" || (type === "area" && settings.split !== null);
  return {
    x,
    y: type === "scatter" || type === "box" ? numbers : settings.fn === "unique" ? all : numbers,
    split: all.filter((index) => index !== settings.x),
    fns: mustAdd ? additive : every,
    numbers,
  };
}

export function possible(type: ChartType, columns: Column[]): boolean {
  const numbers = columns.filter(isNumber).length;
  if (type === "scatter" || type === "heatmap") return numbers >= 2;
  if (type === "histogram" || type === "box") return numbers >= 1;
  if (isLine(type)) return columns.some((c) => isNumber(c) || isDate(c));
  if (type === "stacked") return columns.length >= 2;
  return columns.length >= 1;
}

/** Keeps what still fits after a change, and picks something sensible where it does not. */
export function reconcile(settings: Settings, columns: Column[]): Settings {
  const next = { ...settings };
  const categories = where(columns, (c) => !isNumber(c) && !isDate(c));
  const pick = (current: number | null, allowed: number[], preferred: number[] = []) =>
    current !== null && allowed.includes(current)
      ? current
      : (preferred.find((i) => allowed.includes(i)) ?? allowed[0] ?? null);

  if (!choices(next, columns).fns.includes(next.fn)) next.fn = "count";
  const dates = where(columns, isDate);
  next.x = pick(next.x, choices(next, columns).x, isLine(next.type) ? dates : categories);
  // A split column that is now the x axis, or gone, is dropped.
  if (next.split !== null && !choices(next, columns).split.includes(next.split)) next.split = null;
  if (next.type === "stacked" && next.split === null) {
    next.split = pick(null, choices(next, columns).split, categories);
  }
  if (next.type === "box") {
    if (next.x !== null && !categories.includes(next.x)) next.x = null;
  }
  const { y, numbers } = choices(next, columns);
  const needsY = next.type === "scatter" || next.type === "box" || next.fn !== "count";
  next.y = needsY ? pick(next.y, y, numbers.filter((i) => i !== next.x)) : next.y;
  // A column against itself is a straight line that says nothing.
  if (next.type === "scatter" && next.y === next.x) {
    next.y = y.find((i) => i !== next.x) ?? next.y;
  }
  if (next.type === "heatmap") {
    next.columns = next.columns.filter((i) => numbers.includes(i));
    if (next.columns.length < 2) next.columns = numbers.slice(0, 6);
  }
  if (isShare(next.type)) next.limit = Math.min(next.limit, 7);
  else if (next.limit < 5) next.limit = 20;
  return next;
}

/** What a new chart starts with: the money of sales by `amount`, else the first numbers. */
export function initial(columns: Column[], sheet = 0, amount: number | null = null): Settings {
  const numbers = where(columns, isNumber);
  return reconcile(
    {
      type: "bar",
      sheet,
      x: null,
      y: amount ?? numbers[0] ?? null,
      fn: numbers.length ? "sum" : "count",
      split: null,
      period: "month",
      order: "value",
      limit: 20,
      bins: null,
      method: "pearson",
      columns: [],
      filters: [],
      title: "",
      xLabel: "",
      yLabel: "",
      legend: true,
      dataLabels: false,
    },
    columns,
  );
}

const needsValue = (op: FilterOp) => op !== "is_missing" && op !== "not_missing";

/** The chart to ask for, or null while a required choice is missing. */
export function toConfig(settings: Settings, columns: Column[]): ChartConfig | null {
  const filters = [];
  for (const row of settings.filters) {
    if (!needsValue(row.op)) {
      filters.push({ column: row.column, op: row.op });
      continue;
    }
    const value =
      row.op === "in"
        ? row.value.split(",").map((v) => v.trim()).filter(Boolean)
        : row.op === "between"
          ? [row.value.trim(), row.to.trim()]
          : row.value.trim();
    // A filter still being typed is left out rather than sent half made.
    if (Array.isArray(value) ? !value.length || value.some((v) => !v) : !value) return null;
    filters.push({ column: row.column, op: row.op, value });
  }
  const common = {
    sheet: settings.sheet,
    filters,
    title: settings.title,
    x_label: settings.xLabel,
    y_label: settings.yLabel,
    legend: settings.legend,
    data_labels: settings.dataLabels,
  };
  const { type, x, y, split, fn } = settings;
  if (type === "heatmap") {
    if (settings.columns.length < 2) return null;
    return { ...common, type, columns: settings.columns, method: settings.method };
  }
  if (type === "box") return y === null ? null : { ...common, type, y, x };
  if (x === null) return null;
  if (type === "histogram") return { ...common, type, x, bins: settings.bins };
  if (type === "scatter") return y === null ? null : { ...common, type, x, y, split };

  if (fn !== "count" && y === null) return null;
  const measure = { fn, column: fn === "count" ? null : y };
  const period = columns[x] && isDate(columns[x]) ? settings.period : null;
  if (type === "pie" || type === "donut") {
    return { ...common, type, x, period, y: measure, limit: settings.limit };
  }
  if (type === "stacked" && split === null) return null;
  return {
    ...common,
    type,
    x,
    period,
    y: measure,
    split,
    order: settings.order,
    limit: settings.limit,
  };
}

/** Puts a saved chart back into the builder. */
export function fromConfig(config: ChartConfig, columns: Column[]): Settings {
  const settings = initial(columns, config.sheet ?? 0);
  Object.assign(settings, {
    type: config.type,
    title: config.title ?? "",
    xLabel: config.x_label ?? "",
    yLabel: config.y_label ?? "",
    legend: config.legend ?? true,
    dataLabels: config.data_labels ?? false,
    filters: (config.filters ?? []).map((f) => ({
      column: f.column,
      op: f.op,
      value: Array.isArray(f.value)
        ? f.op === "between"
          ? f.value[0]
          : f.value.join(", ")
        : (f.value ?? ""),
      to: Array.isArray(f.value) && f.op === "between" ? f.value[1] : "",
    })),
  });
  if (config.type === "heatmap") {
    return { ...settings, columns: config.columns, method: config.method ?? "pearson" };
  }
  if (config.type === "box") return { ...settings, y: config.y, x: config.x ?? null };
  settings.x = config.x;
  if (config.type === "histogram") return { ...settings, bins: config.bins ?? null };
  if (config.type === "scatter") return { ...settings, y: config.y, split: config.split ?? null };
  return {
    ...settings,
    fn: (config.y?.fn ?? "count") as Fn,
    y: config.y?.column ?? settings.y,
    period: config.period ?? "month",
    limit: config.limit ?? settings.limit,
    split: "split" in config ? (config.split ?? null) : null,
    order: "order" in config ? (config.order ?? "value") : "value",
  };
}
