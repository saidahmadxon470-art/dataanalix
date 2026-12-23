import type { Metadata } from "next";
import { getFormatter, getTranslations } from "next-intl/server";

import { Card, PageHeader, Section } from "@/components/card";
import { TextLink } from "@/components/ui";
import { api } from "@/lib/api";
import { requireUser } from "@/lib/auth/session";
import { supportEmail } from "@/lib/env";
import { fileSize } from "@/lib/format";
import type { Usage } from "@dataanalix/shared-types";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getTranslations("help"))("title") };
}

export default async function HelpPage() {
  await requireUser();
  const [t, usage, format, result] = await Promise.all([
    getTranslations("help"),
    getTranslations("usage"),
    getFormatter(),
    api<Usage>("/usage"),
  ]);
  // The numbers are this user's real limits, never a copy that could go out of date.
  const limits = (result.ok ? result.data.limits : [])
    // AI limits are left out: AI is off in the beta, and the Usage screen still lists them.
    .filter((l) => l.limit !== null && !l.metric.startsWith("ai_"))
    .map((l) => {
      const name = `${usage(`metrics.${l.metric}.title`)} (${usage(`periodsInline.${l.period}`)})`;
      const value = l.unit === "bytes" ? fileSize(format, l.limit!) : format.number(l.limit!);
      return { key: `${l.metric}:${l.period}`, text: `${name}: ${value}` };
    });
  const email = supportEmail();
  const list = (keys: Parameters<typeof t>[0][]) => (
    <ul className="list-disc space-y-1 pl-5 text-sm">
      {keys.map((key) => (
        <li key={key}>{t(key)}</li>
      ))}
    </ul>
  );

  return (
    <>
      <PageHeader title={t("title")} description={t("intro")} />

      <Section title={t("startTitle")}>
        <Card>
          <ol className="list-decimal space-y-1 pl-5 text-sm">
            {(["start1", "start2", "start3", "start4"] as const).map((key) => (
              <li key={key}>{t(key)}</li>
            ))}
          </ol>
        </Card>
      </Section>

      <Section title={t("filesTitle")}>
        <Card>{list(["files1", "files2", "files3", "files4"])}</Card>
      </Section>

      <Section title={t("limitsTitle")}>
        <Card>
          {limits.length === 0 ? (
            <p className="text-sm">
              <TextLink href="/usage">{t("seeUsage")}</TextLink>
            </p>
          ) : (
            <ul className="list-disc space-y-1 pl-5 text-sm">
              {limits.map((l) => (
                <li key={l.key}>{l.text}</li>
              ))}
            </ul>
          )}
        </Card>
      </Section>

      <Section title={t("canTitle")}>
        <Card>{list(["can1", "can2", "can3", "can4"])}</Card>
      </Section>

      <Section title={t("knownTitle")}>
        <Card>{list(["known1", "known2", "known3", "known4", "known5"])}</Card>
      </Section>

      <Section title={t("privacyTitle")}>
        <Card>{list(["privacy1", "privacy2", "privacy3", "privacy4"])}</Card>
        <p className="text-sm">
          <TextLink href="/settings">{t("deleteLink")}</TextLink>
        </p>
      </Section>

      <Section title={t("contactTitle")}>
        <Card>
          <p className="text-sm">
            <TextLink href="/feedback">{t("feedbackLink")}</TextLink>
          </p>
          {email && (
            <p className="text-sm">
              {t("email")}{" "}
              <a href={`mailto:${email}`} className="font-medium text-brand-700 underline">
                {email}
              </a>
            </p>
          )}
        </Card>
      </Section>
    </>
  );
}
