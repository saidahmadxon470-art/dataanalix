import Link from "next/link";
import { useTranslations } from "next-intl";

import { buttonClass } from "./button";

export type Choice = { value: string; label: string };

type Select = { name: string; label: string; value: string; options: Choice[] };

const control =
  "w-full rounded-lg border border-field bg-surface px-3 py-2 text-sm text-ink " +
  "focus:border-brand-600 focus:outline-2 focus:outline-brand-600/30";

/**
 * Search and filters as a plain GET form: the address says what is shown, so a filtered list
 * can be reloaded, shared with oneself and used with the back button, and it needs no script.
 */
export function ListFilters({
  action,
  q,
  placeholder,
  selects = [],
  dates = [],
  hidden = {},
  active,
}: {
  action: string;
  q: string;
  placeholder: string;
  selects?: Select[];
  dates?: { name: string; label: string; value: string }[];
  hidden?: Record<string, string>;
  /** Whether anything narrows the list, to offer a way back. */
  active: boolean;
}) {
  const t = useTranslations("workspace");
  return (
    <form
      action={action}
      method="get"
      role="search"
      className="flex flex-wrap items-end gap-3 rounded-card border border-line bg-surface p-3"
    >
      {Object.entries(hidden).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      <label className="flex min-w-48 flex-1 flex-col gap-1 text-xs font-medium text-muted">
        {t("search")}
        <input
          type="search"
          name="q"
          defaultValue={q}
          maxLength={100}
          placeholder={placeholder}
          className={control}
        />
      </label>
      {selects.map((select) => (
        <label
          key={select.name}
          className="flex min-w-32 flex-col gap-1 text-xs font-medium text-muted"
        >
          {select.label}
          <select name={select.name} defaultValue={select.value} className={control}>
            {select.options.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      ))}
      {dates.map((date) => (
        <label key={date.name} className="flex flex-col gap-1 text-xs font-medium text-muted">
          {date.label}
          <input type="date" name={date.name} defaultValue={date.value} className={control} />
        </label>
      ))}
      <div className="flex gap-2">
        <button type="submit" className={buttonClass("primary")}>
          {t("apply")}
        </button>
        {active && (
          <Link href={action} className={buttonClass("secondary")}>
            {t("reset")}
          </Link>
        )}
      </div>
    </form>
  );
}

/** Previous and next links, for a list that is read a page at a time. */
export function Pager({
  total,
  offset,
  shown,
  limit,
  href,
}: {
  total: number;
  offset: number;
  shown: number;
  limit: number;
  /** The address of the page that starts at `offset`. */
  href: (offset: number) => string;
}) {
  const t = useTranslations("workspace");
  if (total <= limit && offset === 0) return null;
  const hasNext = offset + shown < total;
  return (
    <nav
      aria-label={t("results", { from: offset + 1, to: offset + shown, total })}
      className="flex flex-wrap items-center justify-between gap-3 text-sm"
    >
      <span className="text-muted">
        {t("results", { from: offset + 1, to: offset + shown, total })}
      </span>
      <span className="flex gap-2">
        {offset > 0 ? (
          <Link href={href(Math.max(0, offset - limit))} className={buttonClass("secondary")}>
            {t("previous")}
          </Link>
        ) : null}
        {hasNext ? (
          <Link href={href(offset + limit)} className={buttonClass("secondary")}>
            {t("next")}
          </Link>
        ) : null}
      </span>
    </nav>
  );
}
