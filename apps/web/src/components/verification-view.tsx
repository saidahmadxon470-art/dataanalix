import { useFormatter, useTranslations } from "next-intl";

import type { Verification, VerificationCheck, VerificationStatus } from "@dataanalix/shared-types";

import { Badge, type Tone } from "./badge";
import { Icon } from "./icons";
import { Fold } from "./ui";

const TONE: Record<VerificationStatus, Tone> = {
  verified: "good",
  partially_verified: "wait",
  unverified: "neutral",
  failed: "bad",
};
const SHORT = 12;
const MARK = {
  passed: { icon: "check", tone: "text-green-800" },
  failed: { icon: "close", tone: "text-red-700" },
  skipped: { icon: "same", tone: "text-muted" },
} as const;

type Translate = ReturnType<typeof useTranslations<"verification">>;

/** The status in words (never only a colour or a mark). */
export function VerificationBadge({ status }: { status: VerificationStatus }) {
  const t = useTranslations("verification");
  return <Badge tone={TONE[status]}>{t(`heading_${status}`)}</Badge>;
}

/** What the answer's results section is called: never better than what was actually checked. */
export function resultsHeading(status: VerificationStatus | null | undefined): VerificationStatus {
  return status ?? "unverified";
}

function reasonText(t: Translate, code: string | null | undefined) {
  if (!code) return null;
  const key = `reason_${code}`;
  return t.has(key as "reason_other") ? t(key as "reason_other") : t("reason_other");
}

function checkName(t: Translate, name: string) {
  const key = `check_${name.replace(".", "_")}`;
  return t.has(key as "check_sheet") ? t(key as "check_sheet") : name;
}

function Check({ check }: { check: VerificationCheck }) {
  const t = useTranslations("verification");
  const format = useFormatter();
  const { icon, tone } = MARK[check.outcome];
  return (
    <li className="flex min-w-0 gap-2.5">
      <span className={`shrink-0 ${tone}`}>
        <Icon name={icon} className="size-5" />
        <span className="sr-only">{t(`outcome_${check.outcome}`)}</span>
      </span>
      <div className="min-w-0">
        <p className="break-words">
          {checkName(t, check.name)}
          {check.compared > 1 && (
            <span className="text-muted">
              {" "}
              {t("compared", { count: format.number(check.compared) })}
            </span>
          )}
        </p>
        {check.code && <p className="break-words text-muted">{reasonText(t, check.code)}</p>}
        {check.mismatches.some((m) => "expected" in m) && (
          <div className="mt-1 overflow-x-auto">
            <table className="w-full text-left">
              <thead>
                <tr className="text-muted">
                  <th className="pr-3 font-medium">{t("where")}</th>
                  <th className="pr-3 font-medium">{t("expected")}</th>
                  <th className="font-medium">{t("stored")}</th>
                </tr>
              </thead>
              <tbody>
                {check.mismatches.map((m, index) => (
                  <tr key={index}>
                    <td className="pr-3 break-all">{String(m.path)}</td>
                    <td className="figure pr-3">{JSON.stringify(m.expected)}</td>
                    <td className="figure">{JSON.stringify(m.actual)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {check.more > 0 && (
              <p className="mt-1 text-muted">{t("moreMismatches", { count: check.more })}</p>
            )}
          </div>
        )}
      </div>
    </li>
  );
}

/**
 * Everything a reader needs to judge one check of a result: what came out and why, how it was
 * done, each part with its outcome, and where the numbers come from (run, file, plan step).
 */
export function VerificationDetails({ verification }: { verification: Verification | null | undefined }) {
  const t = useTranslations("verification");
  const format = useFormatter();
  if (!verification) return <p className="text-sm text-muted">{t("noRecord")}</p>;
  const reason = reasonText(t, verification.reason);
  const facts: [string, string | null | undefined][] = [
    [t("checkedAt"), format.dateTime(new Date(verification.created_at), { dateStyle: "medium", timeStyle: "short" })],
    [t("took"), t("ms", { ms: verification.duration_ms })],
    [t("run"), verification.run_id],
    [t("dataset"), verification.dataset_sha256.slice(0, SHORT)],
    [t("resultFingerprint"), verification.result_sha256?.slice(0, SHORT)],
    [t("verifierVersion"), verification.verifier_version],
    [t("engineVersion"), verification.engine_version],
  ];
  return (
    <div className="flex min-w-0 flex-col gap-4 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <VerificationBadge status={verification.status} />
        {reason && <span className="min-w-0 break-words">{reason}</span>}
      </div>
      {verification.changed_since && (
        <p role="alert" className="text-red-700">
          {t("changedSince")}
        </p>
      )}
      <p className="text-muted">{t("method")}</p>
      <ul className="flex flex-col gap-2">
        {verification.checks.map((check, index) => (
          <Check key={`${check.name}-${index}`} check={check} />
        ))}
      </ul>
      <Fold label={t("lineage")}>
        <dl className="grid gap-x-6 gap-y-2 sm:grid-cols-2">
          {facts.map(([label, value]) =>
            value ? (
              <div key={label} className="min-w-0">
                <dt className="text-muted">{label}</dt>
                <dd className="break-all">{value}</dd>
              </div>
            ) : null,
          )}
        </dl>
      </Fold>
    </div>
  );
}
