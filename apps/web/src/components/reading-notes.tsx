import { useTranslations } from "next-intl";

import type { ReadingNote } from "@dataanalix/shared-types";

/** These say something else when the file allows another reading. */
const OTHER_WORDS = ["number", "date", "totals", "sheet", "unfolded"] as const;
type OtherWords = (typeof OTHER_WORDS)[number];

const reworded = (code: string): code is OtherWords =>
  (OTHER_WORDS as readonly string[]).includes(code);

/** What was concluded about how a sheet is written, for the user to see whether it is right. */
export function ReadingNotes({
  notes,
  columnName,
  sheetName,
}: {
  notes: ReadingNote[];
  columnName: (index: number) => string;
  sheetName: string;
}) {
  const t = useTranslations("reading");
  return (
    <ul className="flex flex-col gap-1.5 text-sm">
      {notes.map((note, i) => {
        const names = note.names ?? [];
        const more = (note.count ?? 0) - names.length;
        const values = {
          name: note.column == null ? sheetName : columnName(note.column),
          written: note.written ?? "",
          read: note.read ?? "",
          count: note.count ?? 0,
          row: note.row ?? 0,
          names:
            names.join(note.code === "multiplied" ? " × " : ", ") +
            (names.length > 0 && more > 0 ? `, +${more}` : ""),
        };
        if (note.sure) {
          return (
            <li key={i} className="text-muted">
              {t(`note.${note.code}`, values)}
            </li>
          );
        }
        return (
          <li key={i} className="text-amber-800">
            <span className="font-medium">{t("check")}</span>{" "}
            {reworded(note.code)
              ? t(`unsure.${note.code}`, values)
              : t(`note.${note.code}`, values)}
          </li>
        );
      })}
    </ul>
  );
}
