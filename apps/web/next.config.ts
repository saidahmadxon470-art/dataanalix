import type { NextConfig } from "next";

const securityHeaders = [
  { key: "X-Frame-Options", value: "DENY" }, // no login page inside someone else's frame
  { key: "X-Content-Type-Options", value: "nosniff" },
  // Confirmation links carry a one-time token; never send the address to other sites.
  { key: "Referrer-Policy", value: "same-origin" },
];

const nextConfig: NextConfig = {
  // The dev server would otherwise print form values (names, emails) for every action.
  logging: { serverFunctions: false },
  // The profile page became part of settings.
  redirects: async () => [{ source: "/profile", destination: "/settings", permanent: false }],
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

export default nextConfig;
