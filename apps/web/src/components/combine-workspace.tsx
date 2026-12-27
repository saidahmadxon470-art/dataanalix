"use client";

import { useRouter } from "next/navigation";
import { useFormatter, useTranslations } from "next-intl";
import { useEffect, useState, type FormEvent, type ReactNode } from "react";

import { apiErrorKey, type ErrorKey } from "@/lib/api-errors";
import type { CombinePreview, CombineRequest, CombineSummary } from "@dataanalix/shared-types";

import { buttonClass, fieldClass } from "./button";
import { Card } from "./card";
import { useDeskWords } from "./desk/words";
import { Segments } from "./desk/panels";
import { Icon } from "./icons";
import { Skeleton } from "./states";
import { Fold } from "./ui";

type FileItem = { id: string; name: string; rows: number | null };
type Options = Partial<Omit<CombineRequest, "datasets" | "source_column">>;

const MOST_FILES = 12;
/** Files that are listed at first. */
const FIRST_FILES = 8;
const POLL_MS = 1000;

async function send(path: string, body: object, signal?: AbortSignal) {
  try {
    const response = await fetch(`/api/combinations${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    });
    const answer = await response.json().catch(() => null);
    if (!response.ok) return { problem: apiErrorKey(String(answer?.error?.code ?? "")) };
    return { answer };
  } catch {
    return { problem: "unavailable" as ErrorKey };
  }
}

/** Choose the files, see what they would be as one, and save it. The files stay as they are. */
export function CombineWorkspace({ files, chosen }: { files: FileItem[]; chosen?: string }) {
  const t = useTranslations("combine");
  const errors = useTranslations("errors");
  const format = useFormatter();
  const router = useRouter();
  const [picked, setPicked] = useState(files.filter((f) => f.id === chosen).map((f) => f.id));
  const [options, setOptions] = useState<Options>({});
  const [marked, setMarked] = useState(false);
  const [all, setAll] = useState(false);
  const [found, setFound] = useState<{ asked: string; summary: CombineSummary } | null>(null);
  const [problem, setProblem] = useState<{ asked: string; key: ErrorKey } | null>(null);
  const [saving, setSaving] = useState(false);

  const request = { ...options, datasets: picked, ...(marked && { source_column: t("fileColumn") }) };
  const asked = picked.length < 2 ? "" : JSON.stringify(request);
  const busy = asked !== "" && found?.asked !== asked && problem?.asked !== asked;
  const summary = asked ? found?.summary : undefined;
  const refused = problem?.asked === asked ? problem.key : null;

  useEffect(() => {
    if (!asked) return;
    const stop = new AbortController();
    let again: ReturnType<typeof setTimeout>;
    const ask = async () => {
      const result = await send("/preview", JSON.parse(asked), stop.signal);
      if (stop.signal.aborted) return;
      const preview = result.answer as CombinePreview | undefined;
      if (preview?.status === "preparing") {
        again = setTimeout(ask, POLL_MS);
      } else if (preview?.summary) {
        setFound({ asked, summary: preview.summary });
      } else {
        const key = result.problem ?? apiErrorKey(String(preview?.error_code ?? ""));
        setProblem({ asked, key });
      }
    };
    again = setTimeout(ask, 250); // several files are ticked one after another
    return () => {
      stop.abort();
      clearTimeout(again);
    };
  }, [asked]);

  function toggle(id: string) {
    setPicked((now) => (now.includes(id) ? now.filter((one) => one !== id) : [...now, id]));
    setOptions({}); // what fitted the other files may not fit these
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = String(new FormData(event.currentTarget).get("name") ?? "").trim();
    if (!summary || !name) return;
    setSaving(true);
    // Exactly what is on the screen, not what the server would choose once more.
    const shown =
      summary.mode === "lookup"
        ? { mode: summary.mode, order: summary.order, keys: summary.keys, add: summary.add }
        : { mode: summary.mode, once: (summary.repeated?.dropped ?? 0) > 0 };
    const result = await send("", { ...request, ...shown, name });
    if (result.answer) return router.push(`/datasets/${result.answer.dataset.id}`);
    setProblem({ asked, key: result.problem ?? "generic" });
    setSaving(false);
  }

  const listed = all ? files : files.filter((f, n) => n < FIRST_FILES || picked.includes(f.id));
  const names = picked.map((id) => files.find((f) => f.id === id)!.name);

  return (
    <div className="flex min-w-0 flex-col gap-4 sm:gap-5">
      <Card className="flex flex-col gap-3">
        <fieldset className="flex min-w-0 flex-col gap-1">
          <legend className="mb-2 text-lg font-semibold">{t("which")}</legend>
          {listed.map((file) => (
            <label
              key={file.id}
              className="flex min-h-11 min-w-0 cursor-pointer items-center gap-3 rounded-lg px-2 hover:bg-canvas"
            >
              <input
                type="checkbox"
                className="size-5 shrink-0 accent-brand-600"
                checked={picked.includes(file.id)}
                disabled={!picked.includes(file.id) && picked.length >= MOST_FILES}
                onChange={() => toggle(file.id)}
              />
              <span className="min-w-0 flex-1 truncate font-medium">{file.name}</span>
              {file.rows !== null && (
                <span className="shrink-0 text-sm text-muted">{t("rows", { count: file.rows })}</span>
              )}
            </label>
          ))}
        </fieldset>
        {listed.length < files.length && (
          <button type="button" className={buttonClass("ghost", "self-start")} onClick={() => setAll(true)}>
            {t("allFiles", { count: files.length })}
          </button>
        )}
        {picked.length < 2 && <p className="text-sm text-muted">{t("pickTwo")}</p>}
      </Card>

      {refused && (
        <Card>
          <p role="alert" className="flex gap-2">
            <Icon name="alert" className="mt-0.5 size-5 text-bad" />
            {errors(refused)}
          </p>
          {options.mode && (
            <button type="button" className={buttonClass("secondary", "mt-4")} onClick={() => setOptions({})}>
              {t("startAgain")}
            </button>
          )}
        </Card>
      )}
      {busy && !summary && (
        <div aria-busy="true">
          <p role="status" className="mb-3 px-1 text-muted">
            {t("looking")}
          </p>
          <Skeleton className="h-64 !rounded-card" />
        </div>
      )}

      {summary && !refused && (
        <Card className={`flex flex-col gap-5 ${busy ? "opacity-60" : ""}`}>
          <div className="flex flex-col gap-3" aria-busy={busy}>
            {picked.length === 2 && (
              <div className="flex">
                <Segments
                  label={t("way")}
                  value={summary.mode}
                  onChange={(mode) => setOptions({ mode })}
                  options={[
                    { value: "stack", label: t("stack") },
                    { value: "lookup", label: t("lookup") },
                  ]}
                />
              </div>
            )}
            <h2 className="text-lg font-semibold">
              {summary.mode === "stack"
                ? t("stackResult", { count: summary.rows })
                : t("lookupResult", {
                    list: summary.parts[1].name,
                    sales: summary.parts[0].name,
                  })}
            </h2>
          </div>
          {summary.mode === "stack" ? (
            <Stacked
              summary={summary}
              options={options}
              onChange={setOptions}
              marked={marked}
              onMark={setMarked}
            />
          ) : (
            <LookedUp key={summary.order.join()} summary={summary} onChange={setOptions} />
          )}
          <Fold label={t("example")} open>
            <Example summary={summary} />
          </Fold>
          <form onSubmit={save} className="flex flex-col gap-3 border-t border-line pt-5">
            <label className="flex max-w-md flex-col gap-1.5 text-sm font-medium">
              {t("name")}
              <input
                key={names.join()}
                name="name"
                required
                maxLength={120}
                defaultValue={names.join(" + ").slice(0, 120)}
                className={fieldClass}
              />
            </label>
            <p className="text-sm text-muted">{t("untouched")}</p>
            <button className={buttonClass("primary", "self-start")} disabled={busy || saving}>
              <Icon name="check" className="size-5" />
              {saving ? t("saving") : t("save", { rows: format.number(summary.rows) })}
            </button>
          </form>
        </Card>
      )}
    </div>
  );
}

const Said = ({ children, bad = false }: { children: ReactNode; bad?: boolean }) => (
  <p className="flex gap-2">
    <Icon name={bad ? "alert" : "check"} className={`mt-0.5 size-5 ${bad ? "text-bad" : "text-good"}`} />
    <span className="min-w-0 break-words">{children}</span>
  </p>
);

const Tick = ({
  checked,
  onChange,
  children,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  children: ReactNode;
}) => (
  <label className="flex min-h-11 cursor-pointer items-center gap-3">
    <input
      type="checkbox"
      className="size-5 shrink-0 accent-brand-600"
      checked={checked}
      onChange={(event) => onChange(event.target.checked)}
    />
    <span className="min-w-0 break-words">{children}</span>
  </label>
);

function Stacked({
  summary,
  options,
  onChange,
  marked,
  onMark,
}: {
  summary: CombineSummary;
  options: Options;
  onChange: (options: Options) => void;
  marked: boolean;
  onMark: (marked: boolean) => void;
}) {
  const t = useTranslations("combine");
  const words = useDeskWords();
  const again = summary.repeated;
  const meant = summary.columns.filter((column) => column.by === "meaning");
  const mixed = summary.columns.filter((column) => column.mixed);
  const once = (again?.dropped ?? 0) > 0;
  return (
    <div className="flex flex-col gap-4">
      <ul className="flex flex-col gap-1">
        {summary.parts.map((part, n) => (
          <li key={n} className="flex flex-wrap items-baseline justify-between gap-x-4">
            <span className="min-w-0 font-medium break-words">{part.name}</span>
            <span className="text-sm text-muted">
              {part.first && part.last
                ? t("rowsOf", {
                    count: part.rows,
                    time: words.range({ first: part.first, last: part.last }),
                  })
                : t("rows", { count: part.rows })}
            </span>
          </li>
        ))}
      </ul>
      {!summary.alike && <Said bad>{t("notAlike")}</Said>}
      {mixed.length > 0 && (
        <Said bad>{t("mixed", { names: mixed.map((column) => column.name).join(", ") })}</Said>
      )}
      {(meant.length > 0 || options.by_meaning === false) && (
        <div>
          {meant.length > 0 && <p className="font-medium">{t("meant")}</p>}
          <ul className="my-1 list-disc pl-6 text-muted">
            {meant.map((column) => (
              <li key={column.name}>
                {[...new Set(column.names.filter((name) => name !== null))].join(" = ")}
              </li>
            ))}
          </ul>
          <Tick
            checked={options.by_meaning !== false}
            onChange={(on) => onChange({ ...options, mode: "stack", by_meaning: on })}
          >
            {t("byMeaning")}
          </Tick>
        </div>
      )}
      {again && again.rows > 0 && (
        <fieldset className="flex flex-col gap-1 rounded-lg border border-line p-4">
          <legend className="px-1 font-semibold">{t("repeated", { count: again.rows })}</legend>
          <p className="text-sm text-muted">{t(again.likely ? "repeatedLikely" : "repeatedUnlikely")}</p>
          {([true, false] as const).map((value) => (
            <label key={String(value)} className="flex min-h-11 cursor-pointer items-center gap-3">
              <input
                type="radio"
                name="once"
                className="size-5 shrink-0 accent-brand-600"
                checked={once === value}
                onChange={() => onChange({ ...options, mode: "stack", once: value })}
              />
              {t(value ? "once" : "twice")}
            </label>
          ))}
        </fieldset>
      )}
      <Tick checked={marked} onChange={onMark}>
        {t("mark")}
      </Tick>
    </div>
  );
}

function LookedUp({
  summary,
  onChange,
}: {
  summary: CombineSummary;
  onChange: (options: Options) => void;
}) {
  const t = useTranslations("combine");
  const [sales, list] = summary.order.map((at) => summary.files[at]);
  const found = summary.found!;
  const [left, right] = summary.keys!;
  const add = summary.add!;
  const now: Options = { mode: "lookup", order: summary.order, keys: [left, right], add };
  const key = (side: 0 | 1, columns: typeof sales, value: number, file: string) => (
    <label className="flex min-w-0 flex-1 basis-56 flex-col gap-1.5 text-sm font-medium">
      {t("keyOf", { file })}
      <select
        className={fieldClass}
        value={value}
        onChange={(event) => {
          const at = Number(event.target.value);
          // Another column of the list ties it: which ones are added is chosen anew.
          onChange({ ...now, keys: side ? [left, at] : [at, right], ...(side && { add: undefined }) });
        }}
      >
        {columns.map((column, at) => (
          <option key={at} value={at}>
            {column.name}
          </option>
        ))}
      </select>
    </label>
  );
  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-end gap-3">
        {key(0, sales, left, summary.parts[0].name)}
        {key(1, list, right, summary.parts[1].name)}
        <button
          type="button"
          className={buttonClass("ghost")}
          onClick={() =>
            onChange({ mode: "lookup", order: [...summary.order].reverse(), keys: [right, left] })
          }
        >
          {t("swap")}
        </button>
      </div>
      <fieldset>
        <legend className="font-semibold">{t("add", { file: summary.parts[1].name })}</legend>
        <div className="flex flex-wrap gap-x-6">
          {list.map(
            (column, at) =>
              at !== right && (
                <Tick
                  key={at}
                  checked={add.includes(at)}
                  onChange={(on) =>
                    onChange({
                      ...now,
                      add: on ? [...add, at].sort((a, b) => a - b) : add.filter((one) => one !== at),
                    })
                  }
                >
                  {column.name}
                </Tick>
              ),
          )}
        </div>
      </fieldset>
      <Said bad={found.rows === 0}>{t("found", { count: found.rows, all: summary.rows })}</Said>
      {found.missing > 0 && (
        <Said bad>
          {t("missing", { count: found.missing, names: found.missing_names.join(", ") })}
          {found.missing_count > found.missing_names.length &&
            ` ${t("andMore", { count: found.missing_count - found.missing_names.length })}`}
        </Said>
      )}
      {found.unclear_count > 0 && (
        <Said bad>{t("unclear", { names: found.unclear_names.join(", ") })}</Said>
      )}
    </div>
  );
}

function Example({ summary }: { summary: CombineSummary }) {
  const cell = "max-w-56 truncate px-3 py-2 text-left whitespace-nowrap";
  return (
    <div className="mt-2 overflow-x-auto rounded-lg border border-line" tabIndex={0}>
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-line">
            {summary.names.map((name) => (
              <th key={name} scope="col" className={`${cell} font-semibold`}>
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {summary.examples.map((row, n) => (
            <tr key={n} className="border-b border-line last:border-0">
              {row.map((value, at) => (
                <td key={at} className={cell}>
                  {value}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
