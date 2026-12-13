import Link from "next/link";

import { LanguageSwitch } from "@/components/language-switch";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="flex items-center justify-between px-6 py-4">
        <Link href="/" className="font-semibold tracking-tight">
          DATAANALIX
        </Link>
        <LanguageSwitch />
      </header>
      <main className="flex flex-1 items-start justify-center px-6 py-10 sm:items-center">
        {children}
      </main>
    </div>
  );
}
