"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";

import { archiveEntry, reviewVersion } from "@/actions/knowledge";

import { buttonClass, fieldClass } from "./button";
import { LocalizedForm } from "./localized-form";

/**
 * The next step of one version. Which buttons appear follows the workflow; the API enforces it
 * again, and refuses an author who approves their own text.
 */
export function ReviewControls({
  versionId,
  status,
  blocked,
  own,
}: {
  versionId: string;
  status: string;
  /** The text has a finding that stops it from being reviewed. */
  blocked: boolean;
  /** The signed-in administrator wrote this version. */
  own: boolean;
}) {
  const t = useTranslations("knowledge");
  const e = useTranslations("errors");
  const [state, submit, pending] = useActionState(reviewVersion, {});
  if (status !== "draft" && status !== "pending_review") return null;

  return (
    <LocalizedForm action={submit} className="flex flex-col gap-3">
      <input type="hidden" name="versionId" value={versionId} />
      {status === "pending_review" && (
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          {t("note")}
          <textarea
            name="note"
            rows={2}
            maxLength={1000}
            placeholder={t("notePlaceholder")}
            defaultValue={state.values?.note}
            className={fieldClass}
          />
        </label>
      )}
      {status === "draft" && blocked && <p className="text-sm text-red-700">{t("flagBlocks")}</p>}
      {status === "pending_review" && own && (
        <p className="text-sm text-muted">{t("selfReviewHint")}</p>
      )}
      <div className="flex flex-wrap gap-2">
        {status === "draft" && (
          <button
            name="step"
            value="submit"
            disabled={pending || blocked}
            className={buttonClass("primary")}
          >
            {t("submit")}
          </button>
        )}
        {status === "pending_review" && (
          <>
            <button name="step" value="approve" disabled={pending} className={buttonClass("primary")}>
              {t("approve")}
            </button>
            <button name="step" value="reject" disabled={pending} className={buttonClass("danger")}>
              {t("reject")}
            </button>
            <button
              name="step"
              value="withdraw"
              disabled={pending}
              className={buttonClass("secondary")}
            >
              {t("withdraw")}
            </button>
          </>
        )}
      </div>
      {state.error && (
        <p role="alert" className="text-sm text-red-700">
          {e(state.error)}
        </p>
      )}
    </LocalizedForm>
  );
}

export function ArchiveControl({ entryId }: { entryId: string }) {
  const t = useTranslations("knowledge");
  const e = useTranslations("errors");
  const [state, submit, pending] = useActionState(archiveEntry, {});
  return (
    <LocalizedForm action={submit} className="flex flex-col gap-3">
      <input type="hidden" name="entryId" value={entryId} />
      <p className="text-sm text-muted">{t("archiveHint")}</p>
      <div>
        <button disabled={pending} className={buttonClass("danger")}>
          {t("archive")}
        </button>
      </div>
      {state.error && (
        <p role="alert" className="text-sm text-red-700">
          {e(state.error)}
        </p>
      )}
    </LocalizedForm>
  );
}
