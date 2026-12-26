import { useTranslations } from "next-intl";

import type { AnalystNameRead } from "@dataanalix/shared-types";

const listed = (names: string[]) => names.map((name) => `“${name}”`).join(", ");

/** What each name in the question was read as, when the table writes it otherwise. */
export function NameNotes({ names }: { names: AnalystNameRead[] }) {
  const t = useTranslations("analyst");
  if (names.length === 0) return null;
  return (
    <ul className="flex flex-col gap-0.5 text-sm text-muted break-words">
      {names.map((name) => (
        <li key={`${name.column} ${name.written}`}>
          {t(name.every ? "nameReadEvery" : "nameRead", {
            written: name.written,
            found: listed(name.found),
            count: name.count,
            more: name.count - name.found.length,
          })}
          {name.left_out.length > 0 && (
            <span className="text-amber-800">
              {" "}
              {t("nameLeftOut", { names: listed(name.left_out) })}
            </span>
          )}
        </li>
      ))}
    </ul>
  );
}
