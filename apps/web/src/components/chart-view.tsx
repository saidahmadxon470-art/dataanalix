"use client";

import { BarChart, BoxplotChart, HeatmapChart, LineChart, PieChart, ScatterChart } from "echarts/charts";
import {
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  VisualMapComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { LabelLayout } from "echarts/features";
import { CanvasRenderer, SVGRenderer } from "echarts/renderers";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";

import type { Drawing } from "@/lib/chart-option";

import { buttonClass } from "./button";

echarts.use([
  BarChart,
  BoxplotChart,
  HeatmapChart,
  LineChart,
  PieChart,
  ScatterChart,
  DataZoomComponent,
  GridComponent,
  LegendComponent,
  TitleComponent,
  TooltipComponent,
  VisualMapComponent,
  LabelLayout,
  CanvasRenderer,
  SVGRenderer,
]);

const TABLE_ROWS = 200;

const fileName = (title: string) =>
  title.replace(/[\\/:*?"<>|\u0000-\u001f]+/g, " ").trim().slice(0, 80) || "chart";

function save(url: string, name: string) {
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
}

/** The picture, its table and its downloads. */
export function ChartView({ drawing, name }: { drawing: Drawing; name: string }) {
  const t = useTranslations("charts");
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const [table, setTable] = useState(false);

  useEffect(() => {
    if (!box.current) return;
    const instance = echarts.init(box.current, null, { renderer: "canvas" });
    chart.current = instance;
    const watch = new ResizeObserver(() => instance.resize());
    watch.observe(box.current);
    return () => {
      watch.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption(drawing.option, { notMerge: true });
  }, [drawing]);

  /** Drawn again off screen, without the zoom bar and as large as what is on screen. */
  function exported(renderer: "svg" | "canvas") {
    const shown = chart.current!;
    const size = { width: shown.getWidth(), height: shown.getHeight() };
    const legend = (shown.getOption().legend as { selected?: object }[] | undefined)?.[0];
    const option = {
      ...drawing.option,
      animation: false,
      dataZoom: undefined,
      // What the reader has hidden on screen stays hidden in the file.
      legend: drawing.option.legend
        ? { ...(drawing.option.legend as object), selected: legend?.selected }
        : undefined,
    };
    if (renderer === "svg") {
      const off = echarts.init(null, null, { renderer, ssr: true, ...size });
      off.setOption({ ...option, backgroundColor: "#ffffff" });
      const svg = off.renderToSVGString();
      off.dispose();
      return URL.createObjectURL(new Blob([svg], { type: "image/svg+xml" }));
    }
    const off = echarts.init(document.createElement("div"), null, { renderer, ...size });
    off.setOption(option);
    const url = off.getDataURL({ type: "png", pixelRatio: 2, backgroundColor: "#ffffff" });
    off.dispose();
    return url;
  }

  function download(kind: "png" | "svg") {
    const url = exported(kind === "png" ? "canvas" : "svg");
    save(url, `${fileName(name)}.${kind}`);
    if (kind === "svg") URL.revokeObjectURL(url);
  }

  const { head, rows } = drawing.table;
  const action = buttonClass("secondary", "!min-h-9 !px-3 !py-1");
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap justify-end gap-2">
        {drawing.zoomable && (
          <button
            type="button"
            className={action}
            onClick={() => chart.current?.setOption(drawing.option, { notMerge: true })}
          >
            {t("resetZoom")}
          </button>
        )}
        <button
          type="button"
          className={action}
          aria-pressed={table}
          onClick={() => setTable(!table)}
        >
          {t("table")}
        </button>
        {(["png", "svg"] as const).map((kind) => (
          <button key={kind} type="button" className={action} onClick={() => download(kind)}>
            {kind.toUpperCase()}
          </button>
        ))}
      </div>
      {/* The drawing stays in place while the table is shown, so downloads keep working. */}
      <div ref={box} className="h-80 w-full rounded-lg bg-white sm:h-[28rem]" role="img" aria-label={name} />
      {drawing.zoomable && <p className="text-xs text-muted">{t("zoomHint")}</p>}
      {table && (
        <div className="max-h-96 overflow-auto rounded-lg border border-line">
          <table className="w-full text-left text-sm tabular-nums">
            <thead className="sticky top-0 bg-canvas">
              <tr>
                {head.map((title, at) => (
                  <th key={at} scope="col" className="px-3 py-2 font-semibold">
                    {title}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, TABLE_ROWS).map((row, at) => (
                <tr key={at} className="border-t border-line">
                  {row.map((cell, column) => (
                    <td key={column} className="max-w-64 truncate px-3 py-1.5">
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {rows.length > TABLE_ROWS && (
            <p className="border-t border-line px-3 py-2 text-xs text-muted">
              {t("tableCut", { count: TABLE_ROWS, total: rows.length })}
            </p>
          )}
        </div>
      )}
    </div>
  );
}
