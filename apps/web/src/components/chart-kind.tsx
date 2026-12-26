import type { ChartType } from "@/lib/chart-config";

const DRAWN: Record<ChartType, string> = {
  bar: "M5 20v-7h3v7zM10.5 20V5h3v15zM16 20v-10h3v10z",
  hbar: "M4 5h15v3H4zM4 10.5h10v3H4zM4 16h6v3H4z",
  stacked: "M5 20v-4h3v4zM5 14.5V11h3v3.5zM10.5 20v-7h3v7zM10.5 11.5V5h3v6.5zM16 20v-5h3v5zM16 13.5V9h3v4.5z",
  line: "M4 17l5-6 4 3 7-9",
  area: "M4 20v-4l5-6 4 3 7-8v15z",
  pie: "M12 4a8 8 0 1 0 8 8h-8zM14 3.5V10h6.5A8 8 0 0 0 14 3.5z",
  donut: "M12 4a8 8 0 1 0 0 16 8 8 0 0 0 0-16zm0 4.5a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7z",
  scatter:
    "M6 17.5a1.5 1.5 0 1 0 .01 0zM10 11.5a1.5 1.5 0 1 0 .01 0zM13.5 15a1.5 1.5 0 1 0 .01 0zM15 7.5a1.5 1.5 0 1 0 .01 0zM19 4a1.5 1.5 0 1 0 .01 0z",
  histogram: "M3 20v-4h4v4zM7.5 20v-9h4v9zM12 20V6h4v14zM16.5 20v-7h4v7z",
  box: "M8 8h8v8H8zM8 12h8M12 8V3.5M12 16v4.5M9.5 3.5h5M9.5 20.5h5",
  heatmap: "M4 4h4.6v4.6H4zM9.7 4h4.6v4.6H9.7zM15.4 4H20v4.6h-4.6zM4 9.7h4.6v4.6H4zM15.4 9.7H20v4.6h-4.6zM9.7 15.4h4.6V20H9.7zM15.4 15.4H20V20h-4.6z",
};
const OUTLINE: ChartType[] = ["line", "box"];

/** A small drawing of each kind of chart, to choose by eye. */
export function ChartKind({ type }: { type: ChartType }) {
  const outline = OUTLINE.includes(type);
  return (
    <svg
      viewBox="0 0 24 24"
      className="size-6 shrink-0"
      fill={outline ? "none" : "currentColor"}
      fillRule="evenodd"
      stroke={outline ? "currentColor" : "none"}
      strokeWidth={2}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={DRAWN[type]} />
    </svg>
  );
}
