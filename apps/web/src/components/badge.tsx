import type { ReactNode } from "react";

const TONES = {
  neutral: "bg-canvas text-muted border-line",
  brand: "bg-brand-50 text-brand-700 border-brand-100",
  good: "bg-green-50 text-green-800 border-green-200",
  bad: "bg-red-50 text-red-800 border-red-200",
  wait: "bg-amber-50 text-amber-800 border-amber-200",
};

export type Tone = keyof typeof TONES;

export function Badge({ children, tone = "neutral" }: { children: ReactNode; tone?: Tone }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}
