"use client"; // error boundaries must be Client Components

import { useTranslations } from "next-intl";

import { buttonClass } from "@/components/button";
import { ErrorState } from "@/components/states";

/** Unexpected failures only. Expected API failures are shown by each page. */
export default function AppError({ retry }: { error: unknown; retry: () => void }) {
  const t = useTranslations("errorPage");
  return (
    <ErrorState
      message={t("message")}
      action={
        <button type="button" className={buttonClass("secondary")} onClick={() => retry()}>
          {t("retry")}
        </button>
      }
    />
  );
}
