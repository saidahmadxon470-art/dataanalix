import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getLocale, getMessages, getTranslations } from "next-intl/server";

import { BrowserNumbers } from "@/i18n/browser-numbers";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  return {
    title: { default: "DATAANALIX", template: "%s · DATAANALIX" },
    description: (await getTranslations("brand"))("tagline"),
  };
}

export default async function RootLayout({ children }: LayoutProps<"/">) {
  const [locale, { errors, messages, validation, errorPage, upload, preview, profile, cleaning, charts, ai, analyst, knowledge, reports }] = await Promise.all([
    getLocale(),
    getMessages(),
  ]);
  return (
    <html lang={locale}>
      <body className="min-h-dvh font-sans antialiased">
        {/* Only the texts that client components need are sent to the browser. */}
        <BrowserNumbers>
          <NextIntlClientProvider messages={{ errors, messages, validation, errorPage, upload, preview, profile, cleaning, charts, ai, analyst, knowledge, reports }}>
            {children}
          </NextIntlClientProvider>
        </BrowserNumbers>
      </body>
    </html>
  );
}
