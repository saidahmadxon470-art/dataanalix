import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getMessages, getTranslations } from "next-intl/server";

import { Snow } from "@/components/snow";
import { VisitPing } from "@/components/visit-ping";
import { BrowserNumbers } from "@/i18n/browser-numbers";
import { resolveTheme } from "@/lib/theme-server";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  return {
    title: { default: "DATAANALIX", template: "%s · DATAANALIX" },
    description: (await getTranslations("brand"))("tagline"),
  };
}

export default async function RootLayout({ children }: LayoutProps<"/">) {
  const [locale, theme, { errors, messages, validation, errorPage, upload, preview, reading, profile, cleaning, combine, charts, ai, analyst, desk, knowledge, reports, settings }] = await Promise.all([
    getLocale(),
    resolveTheme(),
    getMessages(),
  ]);
  return (
    <html lang={locale} data-theme={theme}>
      <body className="min-h-dvh font-sans antialiased">
        {/* Only the texts that client components need are sent to the browser. */}
        <BrowserNumbers>
          <NextIntlClientProvider messages={{ errors, messages, validation, errorPage, upload, preview, reading, profile, cleaning, combine, charts, ai, analyst, desk, knowledge, reports, settings }}>
            {children}
          </NextIntlClientProvider>
        </BrowserNumbers>
        <Snow />
        <VisitPing />
      </body>
    </html>
  );
}
