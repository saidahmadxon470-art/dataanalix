import { getTranslations } from "next-intl/server";

import { buttonClass } from "@/components/button";
import { ProviderLogo } from "@/components/provider-logo";
import { AuthCard, Notice } from "@/components/ui";
import { isSignInProblem } from "@/lib/auth/errors";
import { PROVIDER_KEYS } from "@/lib/auth/providers";
import { safeNext } from "@/lib/auth/routes";
import { supportEmail } from "@/lib/env";
import { inviteOnly } from "@/lib/supabase/beta";
import { createClient } from "@/lib/supabase/server";

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const [t, params, invited] = await Promise.all([
    getTranslations("login"),
    searchParams,
    createClient().then(inviteOnly),
  ]);
  const { reason, problem } = params;
  const next = encodeURIComponent(safeNext(params.next));
  const email = supportEmail();
  return (
    <AuthCard title={t("title")}>
      {reason === "expired" && <Notice>{t("expired")}</Notice>}
      {reason === "deleted" && <Notice>{t("deleted")}</Notice>}
      {reason === "signedout" && <Notice>{t("signedOut")}</Notice>}
      {isSignInProblem(problem) && (
        <p role="alert" className="text-sm text-red-700">
          {t(`problems.${problem}`)}
        </p>
      )}
      {invited && (
        <p className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-sm text-amber-900">
          {t("beta")}
          {email && ` ${t("betaContact", { email })}`}
        </p>
      )}
      <div className="flex flex-col gap-3">
        {PROVIDER_KEYS.map((provider) => (
          // Not a <Link>: opening the address starts signing in, so it must not be prefetched.
          <a
            key={provider}
            href={`/auth/${provider}?next=${next}`}
            className={buttonClass("secondary", "min-h-11 w-full")}
          >
            <ProviderLogo provider={provider} />
            {t(`with.${provider}`)}
          </a>
        ))}
      </div>
      <p className="text-sm text-muted">{t("hint")}</p>
    </AuthCard>
  );
}
