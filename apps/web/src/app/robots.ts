import type { MetadataRoute } from "next";

import { PROTECTED } from "@/lib/auth/routes";
import { SITE_URL } from "@/lib/site";

/** Search engines may read the public pages; the rest needs a session and holds people's data. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/", disallow: ["/api/", "/auth/", ...PROTECTED] },
    sitemap: `${SITE_URL}/sitemap.xml`,
  };
}
