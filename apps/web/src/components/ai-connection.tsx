"use client";

import { useFormatter, useTranslations } from "next-intl";
import { useActionState } from "react";

import { checkAI, type AICheckState } from "@/actions/ai";
import type { AIStatus } from "@dataanalix/shared-types";

import { AINotice } from "./ai-notice";
import { Badge } from "./badge";
import { buttonClass } from "./button";
import { Card } from "./card";
import { Fold } from "./ui";

const first: AICheckState = { status: "idle" };

/**
 * The state of the AI connection and a real test of it. It shows what is true: configured or
 * not, and the outcome of an actual call. It never pretends to answer questions.
 */
export function AIConnection({ status }: { status: AIStatus }) {
  const t = useTranslations("ai");
  const errors = useTranslations("errors");
  const format = useFormatter();
  const [state, run, pending] = useActionState(() => checkAI(), first);
  const models = status.models?.length ? status.models : [status.model ?? ""];

  return (
    <Card className="flex flex-col gap-4">
      <p className="flex items-center gap-3">
        <Badge tone={status.available ? "good" : "neutral"}>
          {status.available ? t("connected") : t("notConfigured")}
        </Badge>
      </p>
      {!status.available ? (
        <p className="text-muted">{t("notConfiguredHelp")}</p>
      ) : (
        <>
          <AINotice free={status.free_service ?? false} />
          <Fold label={t("details")}>
            <div className="flex flex-col gap-4 text-sm">
              <div>
                <p className="text-muted">
                  {t(models.length > 1 ? "modelsInTurn" : "model")}
                </p>
                <ol className={models.length > 1 ? "mt-1 list-decimal pl-5" : "mt-1"}>
                  {models.map((model) => (
                    <li key={model} className="break-words">
                      {model}
                    </li>
                  ))}
                </ol>
              </div>
              <form action={run} className="flex flex-col items-start gap-3">
                <button type="submit" disabled={pending} className={buttonClass("secondary")}>
                  {pending ? t("testing") : state.status === "error" ? t("retry") : t("test")}
                </button>
                <p className="text-muted">{t("note")}</p>
                <div aria-live="polite">
                  {state.status === "ok" && (
                    <p className="text-brand-700">
                      {t("ok")}{" "}
                      {state.check.latency_ms !== null &&
                        t("latency", {
                          seconds: format.number(state.check.latency_ms / 1000, {
                            maximumFractionDigits: 1,
                          }),
                        })}
                    </p>
                  )}
                  {state.status === "error" && (
                    <p role="alert" className="text-red-700">
                      {errors(state.error)}
                    </p>
                  )}
                </div>
              </form>
            </div>
          </Fold>
        </>
      )}
    </Card>
  );
}
