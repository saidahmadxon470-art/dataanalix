"use client";

import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";

import { spread, ticks } from "@/lib/desk";
import type { DashboardPoint } from "@dataanalix/shared-types";

import type { DeskWords } from "./words";

/** As drawn on the server; the browser then gives the real room, which is never lower. */
const SIZE = { width: 720, height: 230 };
const ROOM = { top: 14, right: 10, bottom: 26, left: 8 };

/**
 * Sales over time as one line. It is drawn here rather than by the chart library: the home page
 * is what an owner opens on a phone every day, and this is a hundredth of the library's size.
 */
export function Trend({
  points,
  period,
  words,
}: {
  points: DashboardPoint[];
  period: string;
  words: DeskWords;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [{ width, height }, setSize] = useState(SIZE);
  const [at, setAt] = useState<number | null>(null);

  useEffect(() => {
    const element = box.current;
    if (!element) return;
    const watch = new ResizeObserver(() =>
      setSize({
        width: element.clientWidth || SIZE.width,
        height: element.clientHeight || SIZE.height,
      }),
    );
    watch.observe(element);
    return () => watch.disconnect();
  }, []);

  const values = points.map((p) => p.value);
  const lines = ticks(Math.max(...values), Math.min(...values));
  const [least, most] = [lines[0], lines[lines.length - 1]];
  const left = ROOM.left + Math.max(...lines.map((l) => words.short(l).length)) * 7.2 + 8;
  const inner = Math.max(width - left - ROOM.right, 40);
  const tall = height - ROOM.top - ROOM.bottom;
  const x = (n: number) => left + (points.length === 1 ? inner / 2 : (n / (points.length - 1)) * inner);
  const y = (value: number) => ROOM.top + tall - ((value - least) / (most - least)) * tall;
  const path = (from: number, to: number) =>
    points
      .slice(from, to + 1)
      .map((p, n) => `${n ? "L" : "M"}${x(from + n).toFixed(1)} ${y(p.value).toFixed(1)}`)
      .join("");
  // Weeks and months that are only partly in the file are drawn as unfinished.
  const start = points[0]?.partial && points.length > 2 ? 1 : 0;
  const end = points[points.length - 1]?.partial && points.length > 2 ? points.length - 2 : points.length - 1;
  const marks = spread(points.length, Math.max(3, Math.min(6, Math.floor(inner / 112))));

  const nearest = (event: PointerEvent) => {
    const place = event.clientX - (box.current?.getBoundingClientRect().left ?? 0) - left;
    const n = Math.round((place / inner) * (points.length - 1));
    setAt(Math.min(points.length - 1, Math.max(0, n)));
  };
  const step = (event: KeyboardEvent) => {
    const by = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!by) return;
    event.preventDefault();
    setAt((now) => Math.min(points.length - 1, Math.max(0, (now ?? points.length - 1) + by)));
  };

  const years = points[0]?.label.slice(0, 4) !== points[points.length - 1]?.label.slice(0, 4);
  const top = points.reduce((best, p) => (p.value > best.value ? p : best), points[0]);
  const whole = points.slice(start, end + 1);
  const low = whole.reduce((least, p) => (p.value < least.value ? p : least), whole[0]);
  const label = words.t("trendLabel", {
    first: words.point(points[0].label, period),
    last: words.point(points[points.length - 1].label, period),
    top: words.number(top.value),
    topDay: words.point(top.label, period),
    low: words.number(low.value),
    lowDay: words.point(low.label, period),
  });
  const shown = at === null ? null : points[at];
  const tipLeft = at === null ? 0 : Math.min(Math.max(x(at), 84), width - 84);

  return (
    <div
      ref={box}
      className="relative w-full grow touch-pan-y rounded-lg select-none"
      style={{ minHeight: SIZE.height }}
      role="img"
      aria-label={label}
      tabIndex={0}
      onPointerMove={nearest}
      onPointerDown={nearest}
      onPointerLeave={() => setAt(null)}
      onKeyDown={step}
      onBlur={() => setAt(null)}
    >
      <svg width={width} height={height} className="absolute inset-0" aria-hidden="true">
        <defs>
          <linearGradient id="under-line" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="var(--color-mark)" stopOpacity="0.28" />
            <stop offset="1" stopColor="var(--color-mark)" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        {lines.map((line) => (
          <g key={line}>
            <line
              x1={left}
              x2={width - ROOM.right}
              y1={y(line)}
              y2={y(line)}
              stroke="var(--color-line)"
            />
            <text x={left - 8} y={y(line) + 4} textAnchor="end" className="fill-muted text-[12px]">
              {words.short(line)}
            </text>
          </g>
        ))}
        {marks.map((n, place) => (
          <text
            key={n}
            x={x(n)}
            y={height - 6}
            textAnchor={place === marks.length - 1 ? "end" : place === 0 ? "start" : "middle"}
            className="fill-muted text-[12px]"
          >
            {words.tick(points[n].label, period, years)}
          </text>
        ))}
        {end > start && (
          <path
            d={`${path(start, end)}L${x(end)} ${y(0)}L${x(start)} ${y(0)}Z`}
            fill="url(#under-line)"
          />
        )}
        <g fill="none" stroke="var(--color-mark)" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round">
          <path d={path(start, end)} />
          {start > 0 && <path d={path(0, start)} strokeDasharray="2 6" />}
          {end < points.length - 1 && <path d={path(end, points.length - 1)} strokeDasharray="2 6" />}
        </g>
        {at !== null && (
          <>
            <line x1={x(at)} x2={x(at)} y1={ROOM.top} y2={y(least)} stroke="var(--color-muted)" />
            <circle
              cx={x(at)}
              cy={y(points[at].value)}
              r="6"
              fill="var(--color-mark)"
              stroke="var(--color-solid)"
              strokeWidth="2.5"
            />
          </>
        )}
      </svg>
      {shown && (
        <div
          role="status"
          className="glass-bar pointer-events-none absolute top-0 -translate-x-1/2 rounded-lg px-3 py-1.5 text-center text-sm whitespace-nowrap"
          style={{ left: tipLeft }}
        >
          <span className="figure block font-semibold">{words.number(shown.value)}</span>
          <span className="block text-xs text-muted">
            {words.point(shown.label, period)}
            {shown.partial && `, ${words.t("partial")}`}
          </span>
        </div>
      )}
    </div>
  );
}
