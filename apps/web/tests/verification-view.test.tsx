import { cleanup, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { AnalystMessage, Verification } from "@dataanalix/shared-types";

import { AnswerView } from "@/components/answer-view";
import { VerificationBadge, VerificationDetails } from "@/components/verification-view";

import en from "../messages/en.json";
import uz from "../messages/uz.json";

vi.mock("@/actions/analyst", () => ({ confirmPlan: vi.fn() }));

afterEach(cleanup);

const check = (over: object) => ({
  name: "recompute.aggregate",
  kind: "recompute",
  outcome: "passed",
  code: null,
  compared: 6,
  mismatches: [],
  more: 0,
  ...over,
});

const record = (over: Partial<Verification> = {}): Verification =>
  ({
    id: "11111111-1111-4111-8111-111111111111",
    status: "verified",
    reason: null,
    run_id: "22222222-2222-4222-8222-222222222222",
    plan_step: 1,
    operation: "aggregate",
    verifier_version: "1",
    engine_version: "1",
    dataset_sha256: "a".repeat(64),
    result_sha256: "b".repeat(64),
    checks: [check({ name: "run_succeeded", kind: "lineage", compared: 1 }), check({})],
    duration_ms: 12,
    created_at: "2026-12-16T10:00:00Z",
    changed_since: false,
    ...over,
  }) as Verification;

const wrap = (ui: React.ReactNode, locale: "en" | "uz" = "en") =>
  render(
    <NextIntlClientProvider locale={locale} messages={locale === "en" ? en : uz} timeZone="UTC">
      {ui}
    </NextIntlClientProvider>,
  );

const TOTAL = {
  measures: [{ fn: "count", column: null }],
  group_by: [],
  totals: [4321],
  groups: [],
  group_count: 0,
};

const message = (status: string, verification: Verification | null, overall: string | null) =>
  ({
    id: "33333333-3333-4333-8333-333333333333",
    role: "assistant",
    content: "x",
    created_at: "2026-12-16T10:00:00Z",
    answer: {
      status: "answered",
      dataset: { id: "d", name: "Orders", version: "original", sheet: 0 },
      steps: [
        {
          kind: "aggregate",
          operation: "aggregate",
          title: "Sales by city",
          status: "succeeded",
          columns: ["city"],
          names: [],
          empty: false,
          result: { data: TOTAL, rows_used: 6 },
          run_id: "22222222-2222-4222-8222-222222222222",
          verification,
        },
      ],
      explanation: null,
      explanation_state: status === "failed" ? "blocked" : "off",
      verification_status: overall,
      limitation: "",
    },
  }) as unknown as AnalystMessage;

describe("verification status", () => {
  it("says what was checked, in words, for every status", () => {
    for (const status of ["verified", "partially_verified", "unverified", "failed"] as const) {
      wrap(<VerificationBadge status={status} />);
      expect(screen.getByText(new RegExp(en.verification[`heading_${status}`]))).toBeTruthy();
      cleanup();
    }
  });

  it("is shown in Uzbek too", () => {
    wrap(<VerificationBadge status="failed" />, "uz");
    expect(screen.getByText(uz.verification.heading_failed)).toBeTruthy();
  });

  it("lists the checks, the traceability facts and how it was done", () => {
    wrap(<VerificationDetails verification={record()} />);
    expect(screen.getByText(en.verification.method)).toBeTruthy();
    expect(screen.getByText(en.verification.check_run_succeeded)).toBeTruthy();
    expect(screen.getByText(en.verification.check_recompute_aggregate)).toBeTruthy();
    expect(screen.getByText("a".repeat(12))).toBeTruthy(); // dataset fingerprint
    expect(screen.getByText("22222222-2222-4222-8222-222222222222")).toBeTruthy();
  });

  it("shows where a number differs, with what was recalculated and what was stored", () => {
    const failed = record({
      status: "failed",
      reason: "mismatch",
      checks: [
        check({
          outcome: "failed",
          code: "mismatch",
          mismatches: [{ path: "totals[0]", expected: 1600, actual: 999999 }],
          more: 2,
        }),
      ] as Verification["checks"],
    });
    wrap(<VerificationDetails verification={failed} />);
    expect(screen.getAllByText(en.verification.reason_mismatch).length).toBeGreaterThan(0);
    expect(screen.getByText("totals[0]")).toBeTruthy();
    expect(screen.getByText("1600")).toBeTruthy();
    expect(screen.getByText("999999")).toBeTruthy();
    expect(screen.getByText("2 more differences")).toBeTruthy();
  });

  it("explains why a check was not carried out instead of hiding it", () => {
    const skipped = record({
      status: "unverified",
      reason: "unsupported_operation",
      checks: [check({ name: "recompute", outcome: "skipped", code: "unsupported_operation" })] as Verification["checks"],
    });
    wrap(<VerificationDetails verification={skipped} />);
    expect(screen.getAllByText(en.verification.reason_unsupported_operation).length).toBeGreaterThan(0);
    expect(screen.getByText(en.verification.outcome_skipped)).toBeTruthy();
  });

  it("warns when the stored result changed after it was checked", () => {
    wrap(<VerificationDetails verification={record({ status: "failed", changed_since: true })} />);
    expect(screen.getByRole("alert").textContent).toBe(en.verification.changedSince);
  });

  it("says plainly when nothing was checked", () => {
    wrap(<VerificationDetails verification={null} />);
    expect(screen.getByText(en.verification.noRecord)).toBeTruthy();
  });
});

describe("an answer's results section", () => {
  it("is called verified only when the checks passed", () => {
    wrap(<AnswerView message={message("ok", record(), "verified")} conversationId="c" latest />);
    expect(screen.getByRole("heading", { name: new RegExp(en.verification.heading_verified) })).toBeTruthy();
    expect(screen.getByText(en.verification.note_verified)).toBeTruthy();
    expect(screen.getByText("4,321")).toBeTruthy();
  });

  it("is never called verified when a check could not be made", () => {
    const unverified = record({ status: "unverified", reason: "too_large", checks: [] });
    wrap(<AnswerView message={message("ok", unverified, "unverified")} conversationId="c" latest />);
    expect(screen.queryByText(en.verification.heading_verified)).toBeNull();
    expect(screen.getAllByText(en.verification.heading_unverified).length).toBeGreaterThan(0);
  });

  it("treats an answer made before verification as not verified", () => {
    wrap(<AnswerView message={message("ok", null, null)} conversationId="c" latest />);
    expect(screen.queryByText(en.verification.heading_verified)).toBeNull();
    expect(screen.getByText(en.verification.olderAnswer)).toBeTruthy();
  });

  it("hides the numbers of a failed step and says why there is no explanation", () => {
    const failed = record({ status: "failed", reason: "mismatch" });
    wrap(<AnswerView message={message("failed", failed, "failed")} conversationId="c" latest />);
    expect(screen.getAllByText(en.verification.heading_failed).length).toBeGreaterThan(0);
    expect(screen.queryByText("4,321")).toBeNull();
    expect(screen.getByText(en.verification.stepFailedHidden)).toBeTruthy();
    expect(screen.getByText(en.analyst.blocked)).toBeTruthy();
  });

  it("follows the language", () => {
    wrap(<AnswerView message={message("ok", record(), "verified")} conversationId="c" latest />, "uz");
    expect(screen.getByText(uz.verification.note_verified)).toBeTruthy();
  });
});
