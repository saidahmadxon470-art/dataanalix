import { useFormatter } from "next-intl";
import type { ReactNode } from "react";

type Json = string | number | boolean | null | Json[] | { [key: string]: Json };

const isObject = (v: Json): v is { [key: string]: Json } =>
  typeof v === "object" && v !== null && !Array.isArray(v);
const isPrimitive = (v: Json) => v === null || typeof v !== "object";

const EMPTY = "–";
const label = (key: string) => key.replaceAll("_", " ");

/**
 * Any engine result as plain tables and lists, exactly as calculated. Nothing is computed or
 * rounded here beyond how a number is written, so what is read is what the engine returned.
 */
export function ResultTable({ data }: { data: unknown }) {
  const format = useFormatter();

  const cell = (v: Json): ReactNode => {
    if (v === null) return <span className="text-muted">{EMPTY}</span>;
    if (typeof v === "number") return format.number(v, { maximumFractionDigits: 6 });
    if (typeof v === "boolean") return v ? "true" : "false";
    if (typeof v === "string") return v;
    if (Array.isArray(v) && v.every(isPrimitive)) return v.map((x) => String(x ?? "–")).join(", ");
    return JSON.stringify(v);
  };

  const render = (value: Json, depth: number): ReactNode => {
    if (Array.isArray(value)) {
      const rows = value.filter(isObject);
      if (rows.length === 0 || rows.length !== value.length) {
        return <p className="text-sm break-words">{cell(value)}</p>;
      }
      const keys = [...new Set(rows.flatMap((r) => Object.keys(r)))];
      return (
        <div className="max-h-96 overflow-auto rounded-lg border border-line">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-canvas">
              <tr>
                {keys.map((k) => (
                  <th key={k} className="px-3 py-2 font-medium whitespace-nowrap">
                    {label(k)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((row, i) => (
                <tr key={i} className="border-t border-line align-top">
                  {keys.map((k) => (
                    <td key={k} className="px-3 py-1.5 break-words">
                      {cell(row[k] ?? null)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    }
    if (!isObject(value)) return <p className="text-sm break-words">{cell(value)}</p>;
    const entries = Object.entries(value);
    const simple = entries.filter(([, v]) => isPrimitive(v) || (Array.isArray(v) && v.every(isPrimitive)));
    const nested = entries.filter(([k]) => !simple.some(([s]) => s === k));
    return (
      <div className="flex min-w-0 flex-col gap-3">
        {simple.length > 0 && (
          <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-1 text-sm">
            {simple.map(([k, v]) => (
              <div key={k} className="contents">
                <dt className="text-muted">{label(k)}</dt>
                <dd className="break-words">{cell(v)}</dd>
              </div>
            ))}
          </dl>
        )}
        {nested.map(([k, v]) => (
          <div key={k} className="flex min-w-0 flex-col gap-1">
            <h4 className={depth === 0 ? "text-sm font-medium" : "text-xs font-medium text-muted"}>
              {label(k)}
            </h4>
            {render(v, depth + 1)}
          </div>
        ))}
      </div>
    );
  };

  return <>{render((data ?? null) as Json, 0)}</>;
}
