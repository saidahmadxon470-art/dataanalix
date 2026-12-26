import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const securityHeaders = [
  { key: "X-Frame-Options", value: "DENY" }, // no login page inside someone else's frame
  { key: "X-Content-Type-Options", value: "nosniff" },
  // Addresses carry one-time sign-in codes and ids; never send them to other sites.
  { key: "Referrer-Policy", value: "same-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
  // Only over TLS: a plain-http development server must stay reachable.
  ...(process.env.NODE_ENV === "production"
    ? [{ key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" }]
    : []),
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // The dev server would otherwise print form values (names, emails) for every action.
  logging: { serverFunctions: false },
  // The profile page became part of settings.
  redirects: async () => [
    { source: "/profile", destination: "/settings", permanent: false },
    // Workspaces are no longer shown apart: folders are enough.
    { source: "/workspaces/:path*", destination: "/projects", permanent: false },
  ],
  headers: async () => [{ source: "/:path*", headers: securityHeaders }],
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

// The language comes from the user, not the address: see src/i18n/request.ts.
export default createNextIntlPlugin("./src/i18n/request.ts")(nextConfig);
