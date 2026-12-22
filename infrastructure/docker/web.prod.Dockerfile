# Production web image. Build from the repository root:
#   docker build -f infrastructure/docker/web.prod.Dockerfile -t dataanalix-web:<tag> .
# Secrets are read at run time (SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY, AUTH_COOKIE_SECRET,
# API_URL); none is needed, or stored, at build time.
FROM node:26-slim AS build
ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /srv
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/shared-types/package.json packages/shared-types/
RUN npm ci -w @dataanalix/web -w @dataanalix/shared-types --include-workspace-root=false
COPY apps/web apps/web
COPY packages/shared-types packages/shared-types
RUN npm run build -w @dataanalix/web

FROM node:26-slim
ENV NEXT_TELEMETRY_DISABLED=1 NODE_ENV=production
WORKDIR /srv
COPY package.json package-lock.json ./
COPY apps/web/package.json apps/web/
COPY packages/shared-types/package.json packages/shared-types/
RUN npm ci -w @dataanalix/web -w @dataanalix/shared-types --include-workspace-root=false --omit=dev \
    && npm cache clean --force
COPY packages/shared-types packages/shared-types
COPY --from=build /srv/apps/web/.next apps/web/.next
COPY apps/web/public apps/web/public
COPY apps/web/messages apps/web/messages
COPY apps/web/src apps/web/src
COPY apps/web/next.config.ts apps/web/tsconfig.json apps/web/

USER node
EXPOSE 3000
HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=4 \
  CMD node -e "fetch('http://127.0.0.1:3000/api/health').then(r=>process.exit(r.ok?0:1),()=>process.exit(1))"
WORKDIR /srv/apps/web
# Node itself (not npx): a stop signal reaches Next.js, which finishes the requests in progress.
CMD ["node", "/srv/node_modules/next/dist/bin/next", "start", "-H", "0.0.0.0", "-p", "3000"]
