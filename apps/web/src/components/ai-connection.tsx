"use client";

import { useTranslations } from "next-intl";
import { useActionState } from "react";

import { checkAI, type AICheckState } from "@/actions/ai";
import type { AIStatus } from "@dataanalix/shared-types";

import { Badge } from "./badge";
import { buttonClass } from "./button";
import { Card } from "./card";

const first: AICheckState = { status: "idle" };

/**
 * The state of the AI connection and a real test of it. It shows what is true: configured or
 * not, and the outcome of an actual call. It never pretends to answer questions.
 */
export function AIConnection({ status }: { status: AIStatus }) {
  const t = useTranslations("ai");
  const errors = useTranslations("errors");
  const [state, run, pending] = useActionState(() => checkAI(), first);

  return (
    <Card className="flex flex-col gap-4">
      <p className="text-sm text-muted">{t("intro")}</p>
      <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-6 gap-y-2 text-sm">
        <dt className="text-muted">{t("status")}</dt>
        <dd>
          <Badge tone={status.available ? "good" : "neutral"}>
            {status.available ? t("connected") : t("notConfigured")}
          </Badge>
        </dd>
        {status.available && (
          <>
            <dt className="text-muted">{t("provider")}</dt>
            <dd className="break-words">{status.provider}</dd>
            <dt className="text-muted">{t("model")}</dt>
            <dd className="break-words">{status.model}</dd>
          </>
        )}
      </dl>
      {!status.available ? (
        <p className="text-sm text-muted">{t("notConfiguredHelp")}</p>
      ) : (
        <form action={run} className="flex flex-col gap-3">
          <button type="submit" disabled={pending} className={buttonClass("secondary")}>
            {pending ? t("testing") : state.status === "error" ? t("retry") : t("test")}
          </button>
          <p className="text-xs text-muted">{t("note")}</p>
          <div aria-live="polite" className="text-sm">
            {state.status === "ok" && (
              <p className="text-brand-700">
                {t("ok")}{" "}
                {state.check.latency_ms !== null && t("latency", { ms: state.check.latency_ms })}
                {state.check.input_tokens !== null && state.check.output_tokens !== null && (
                  <span className="block text-muted">
                    {t("tokens", {
                      input: state.check.input_tokens,
                      output: state.check.output_tokens,
                    })}
                  </span>
                )}
              </p>
            )}
            {state.status === "error" && (
              <p role="alert" className="text-red-700">
                {errors(state.error)}
              </p>
            )}
          </div>
        </form>
      )}
    </Card>
  );
}
