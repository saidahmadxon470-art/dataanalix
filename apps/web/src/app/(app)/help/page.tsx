import type { Metadata } from "next";
import Link from "next/link";
import { getFormatter, getLocale, getTranslations } from "next-intl/server";
import type { ReactNode } from "react";

import { AINotice } from "@/components/ai-notice";
import { buttonClass } from "@/components/button";
import { PageHeader } from "@/components/card";
import { Icon } from "@/components/icons";
import { TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { getAIStatus } from "@/lib/data";
import { supportEmail } from "@/lib/env";
import { fileSize } from "@/lib/format";
import type { Usage } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("help"))("title") };
}

/** Questions as people ask them, one tap from each answer. */
export default async function HelpPage() {
  await requireUser();
  const [t, format, locale, result, ai] = await Promise.all([
    getTranslations(),
    getFormatter(),
    getLocale(),
    api<Usage>("/usage"),
    getAIStatus(),
  ]);
  const withAI = ai.ok && ai.data.available;
  // The numbers are this user's real limits, never a copy that could go out of date.
  const limits = (result.ok ? result.data.limits : [])
    .filter((l) => l.limit !== null && (withAI || !l.metric.startsWith("ai_")))
    .map((l) => ({
      key: `${l.metric}:${l.period}`,
      name: t(`usage.metrics.${l.metric}.title`),
      period: t(`usage.periodsInline.${l.period}`),
      value: l.unit === "bytes" ? fileSize(format, l.limit!, locale) : format.number(l.limit!),
    }));
  const email = supportEmail();

  return (
    <>
      <PageHeader title={t("help.title")} description={t("help.intro")} />
      <div className="glass w-full max-w-3xl divide-y divide-line rounded-card">
        <Question title={t("help.start")} open>
          <p>{t("help.startBody")}</p>
        </Question>
        <Question title={t("home.whereTitle")}>
          <p>{t("home.whereBody")}</p>
        </Question>
        <Question title={t("help.kinds")}>
          <p>{t("help.kindsBody")}</p>
        </Question>
        <Question title={t("help.wrong")}>
          <p>{t("help.wrongBody")}</p>
        </Question>
        {withAI && (
          <Question title={t("help.trust")}>
            <p>{t("help.trustBody")}</p>
          </Question>
        )}
        <Question title={t("help.privacy")}>
          <p>{t("help.privacyBody")}</p>
          {withAI && <AINotice free={ai.data.free_service ?? false} />}
        </Question>
        <Question title={t("help.analyst")}>
          <p>{t("help.analystBody")}</p>
        </Question>
        <Question title={t("help.missing")}>
          <p>{t("help.missingBody")}</p>
        </Question>
        <Question title={t("help.limits")}>
          {limits.length > 0 && (
            <ul className="flex flex-col divide-y divide-line">
              {limits.map((l) => (
                <li key={l.key} className="flex items-baseline justify-between gap-4 py-1.5">
                  <span>
                    {l.name} <span className="text-muted">({l.period})</span>
                  </span>
                  <span className="figure font-semibold">{l.value}</span>
                </li>
              ))}
            </ul>
          )}
          <p>
            <TextLink href="/usage">{t("help.seeUsage")}</TextLink>
          </p>
        </Question>
        <Question title={t("help.remove")}>
          <p>{t("help.removeBody")}</p>
          <p>
            <TextLink href="/settings">{t("help.openSettings")}</TextLink>
          </p>
        </Question>
      </div>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-3 px-1">
        <p className="text-lg font-semibold">{t("help.contact")}</p>
        <Link href="/feedback" className={buttonClass("primary")}>
          {t("help.write")}
        </Link>
        {email && (
          <a href={`mailto:${email}`} className="font-medium text-brand-700 underline">
            {email}
          </a>
        )}
      </div>
    </>
  );
}

function Question({
  title,
  open = false,
  children,
}: {
  title: string;
  open?: boolean;
  children: ReactNode;
}) {
  return (
    <details className="fold" open={open}>
      <summary className="flex min-h-14 items-center justify-between gap-4 rounded-card px-5 py-3 font-semibold sm:px-6">
        {title}
        <Icon name="chevron" className="fold-arrow size-5 shrink-0 text-muted" />
      </summary>
      <div className="flex max-w-prose flex-col gap-3 px-5 pb-5 sm:px-6">{children}</div>
    </details>
  );
}
