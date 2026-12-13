# Local development image. A production image belongs to the deployment phase.
FROM node:26-slim

ENV NEXT_TELEMETRY_DISABLED=1
WORKDIR /srv
# `docker compose watch` needs the container user to own the synced files.
RUN chown node:node /srv
USER node

COPY --chown=node:node package.json package-lock.json ./
COPY --chown=node:node apps/web/package.json apps/web/
COPY --chown=node:node packages/shared-types/package.json packages/shared-types/
# Only the web app and shared types: root tools such as the Supabase CLI stay out.
RUN npm ci -w @dataanalix/web -w @dataanalix/shared-types --include-workspace-root=false

COPY --chown=node:node apps/web apps/web
COPY --chown=node:node packages/shared-types packages/shared-types

EXPOSE 3000
CMD ["npm", "run", "dev", "-w", "@dataanalix/web", "--", "--hostname", "0.0.0.0"]
