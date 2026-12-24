import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";

import { signInWithCode } from "@/actions/auth";
import { ActionForm } from "@/components/action-form";
import { buttonClass } from "@/components/button";
import { ProviderLogo } from "@/components/provider-logo";
import { QrCode } from "@/components/qr-code";
import { AuthCard, TextLink } from "@/components/ui";
import { loginWith } from "@/lib/auth/errors";
import { safeNext } from "@/lib/auth/routes";
import { telegramStart } from "@/lib/auth/telegram";

/** Opened through /auth/telegram, which gives this browser the secret its codes need. */
export default async function TelegramCodePage({ searchParams }: PageProps<"/login/telegram">) {
  const [t, params, start] = await Promise.all([
    getTranslations("login.telegram"),
    searchParams,
    telegramStart(),
  ]);
  const next = safeNext(params.next);
  if (typeof start === "string") redirect(loginWith(start, next));
  const bot = `@${start.bot}`;
  return (
    <AuthCard title={t("title")}>
      <ol className="flex list-decimal flex-col gap-5 pl-5 marker:font-semibold">
        <li>
          <p>{t("open", { bot })}</p>
          <a
            href={start.link}
            target="_blank"
            rel="noreferrer"
            className={buttonClass("secondary", "mt-3 min-h-11 w-full")}
          >
            <ProviderLogo provider="telegram" />
            {t("openButton")}
          </a>
          {/* Not on a phone: it cannot scan its own screen, and there the button is enough. */}
          <div className="mt-3 hidden items-center gap-4 sm:flex">
            <QrCode qr={start.qr} label={t("qr", { bot })} />
            <p className="text-sm text-muted">{t("scan")}</p>
          </div>
        </li>
        <li>
          <p className="mb-3">{t("type")}</p>
          <ActionForm
            action={signInWithCode}
            hidden={{ next }}
            fields={[{ name: "code", type: "code", label: t("code") }]}
            submitLabel={t("submit")}
          />
        </li>
      </ol>
      <p className="text-sm text-muted">{t("noCode")}</p>
      <p className="text-sm">
        <TextLink href={`/login?${new URLSearchParams({ next })}`}>{t("back")}</TextLink>
      </p>
    </AuthCard>
  );
}
