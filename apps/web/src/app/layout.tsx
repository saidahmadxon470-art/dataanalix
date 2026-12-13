import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "DATAANALIX",
  description: "AI-powered data analytics platform",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-white font-sans text-zinc-900 antialiased dark:bg-zinc-950 dark:text-zinc-100">
        {children}
      </body>
    </html>
  );
}
