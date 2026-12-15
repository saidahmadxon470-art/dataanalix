import { useFormatter, useTranslations } from "next-intl";

import type { Verification, VerificationCheck, VerificationStatus } from "@dataanalix/shared-types";

import { Badge, type Tone } from "./badge";

const TONE: Record<VerificationStatus, Tone> = {
  verified: "good",
  partially_verified: "wait",
  unverified: "neutral",
  failed: "bad",
};
const CHECK = "✓";
const SEPARATOR = " · ";
const SHORT = 12;
const OUTCOME_TONE = { passed: "good", failed: "bad", skipped: "neutral" } as const;

/** The status in words (never only a colour or a mark), with a tick only when verified. */
export function VerificationBadge({ status }: { status: VerificationStatus }) {
  const t = useTranslations("verification");
  return (
    <Badge tone={TONE[status]}>
      {status === "verified" ? `${CHECK} ` : ""}
      {t(`status_${status}`)}
    </Badge>
  );
}

/** What the answer's results section is called: never better than what was actually checked. */
export function resultsHeading(status: VerificationStatus | null | undefined): VerificationStatus {
  return status ?? "unverified";
}

function reasonText(t: ReturnType<typeof useTranslations<"verification">>, code: string | null | undefined) {
  if (!code) return null;
  const key = `reason_${code}`;
  return t.has(key as "reason_other") ? t(key as "reason_other") : t("reason_other");
}

function checkName(t: ReturnType<typeof useTranslations<"verification">>, name: string) {
  const key = `check_${name.replace(".", "_")}`;
  return t.has(key as "check_sheet") ? t(key as "check_sheet") : name;
}

function Check({ check }: { check: VerificationCheck }) {
  const t = useTranslations("verification");
  const format = useFormatter();
  return (
    <li className="flex min-w-0 flex-col gap-1 rounded-md border border-line p-2">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={OUTCOME_TONE[check.outcome]}>{t(`outcome_${check.outcome}`)}</Badge>
        <span className="text-sm font-medium break-words">{checkName(t, check.name)}</span>
        {check.compared > 0 && (
          <span className="text-xs text-muted">{t("compared", { count: format.number(check.compared) })}</span>
        )}
      </div>
      {check.code && (
        <p className="text-xs break-words text-muted">
          {t("reasonLabel")}: {reasonText(t, check.code)}
        </p>
      )}
      {check.mismatches.some((m) => "expected" in m) && (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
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
                  <td className="pr-3 font-mono break-all">{String(m.path)}</td>
                  <td className="pr-3 font-mono">{JSON.stringify(m.expected)}</td>
                  <td className="font-mono">{JSON.stringify(m.actual)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {check.more > 0 && (
            <p className="mt-1 text-xs text-muted">{t("moreMismatches", { count: check.more })}</p>
          )}
        </div>
      )}
    </li>
  );
}

/**
 * Everything a reader needs to judge one verification: the status and why, how it was done,
 * each check with its outcome, and where the numbers come from (run, dataset, plan step).
 */
export function VerificationDetails({ verification }: { verification: Verification | null | undefined }) {
  const t = useTranslations("verification");
  const format = useFormatter();
  if (!verification) {
    return <p className="text-sm text-muted">{t("noRecord")}</p>;
  }
  const kinds = ["lineage", "consistency", "recompute"] as const;
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <VerificationBadge status={verification.status} />
        {reasonText(t, verification.reason) && (
          <span className="text-sm break-words">{reasonText(t, verification.reason)}</span>
        )}
      </div>
      {verification.changed_since && (
        <p role="alert" className="text-sm text-red-700">
          {t("changedSince")}
        </p>
      )}
      <div>
        <h5 className="text-xs font-semibold">{t("methodTitle")}</h5>
        <p className="text-xs text-muted">{t("method")}</p>
      </div>
      {kinds.map((kind) => {
        const checks = verification.checks.filter((c) => c.kind === kind);
        return checks.length === 0 ? null : (
          <div key={kind}>
            <h5 className="mb-1 text-xs font-semibold">{t(`kind_${kind}`)}</h5>
            <ul className="flex flex-col gap-1.5">
              {checks.map((c, index) => (
                <Check key={`${c.name}-${index}`} check={c} />
              ))}
            </ul>
          </div>
        );
      })}
      <dl className="grid gap-2 text-xs sm:grid-cols-2">
        {verification.plan_step != null && (
          <div>
            <dt className="text-muted">{t("stepOf", { n: verification.plan_step })}</dt>
            <dd className="font-mono break-all">{verification.operation}</dd>
          </div>
        )}
        {verification.run_id && (
          <div>
            <dt className="text-muted">{t("run")}</dt>
            <dd className="font-mono break-all">{verification.run_id}</dd>
          </div>
        )}
        <div>
          <dt className="text-muted">{t("dataset")}</dt>
          <dd className="font-mono">{verification.dataset_sha256.slice(0, SHORT)}</dd>
        </div>
        {verification.result_sha256 && (
          <div>
            <dt className="text-muted">{t("resultFingerprint")}</dt>
            <dd className="font-mono">{verification.result_sha256.slice(0, SHORT)}</dd>
          </div>
        )}
        <div>
          <dt className="text-muted">{t("verifierVersion")}</dt>
          <dd>
            {verification.verifier_version}
            {SEPARATOR}
            {t("engineVersion")} {verification.engine_version}
          </dd>
        </div>
        <div>
          <dt className="text-muted">{t("checkedAt")}</dt>
          <dd>
            {format.dateTime(new Date(verification.created_at), {
              dateStyle: "medium",
              timeStyle: "short",
            })}
            {SEPARATOR}
            {t("took", { ms: verification.duration_ms })}
          </dd>
        </div>
      </dl>
    </div>
  );
}
