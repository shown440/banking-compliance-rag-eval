# ═══════════════════════════════════════════════════════════════════
#  ClauseLens web — build the SPA, serve it from nginx.
#
#  Vite inlines every VITE_* value at BUILD time, so the API URL and the
#  whole branding block are build ARGUMENTS, not runtime environment.
#  Rebranding therefore means a rebuild — which is the honest trade-off
#  for a static bundle, and why the values live in frontend/.env and are
#  passed through docker-compose.
#
#  Vite সব VITE_* মান build-এর সময়েই bundle-এ বসিয়ে দেয়। তাই এগুলো
#  runtime env নয়, build argument — আর ব্র্যান্ড বদলাতে rebuild লাগে।
# ═══════════════════════════════════════════════════════════════════

# ── Stage 1: build ─────────────────────────────────────────────────
FROM node:20-alpine AS builder

WORKDIR /build

# Lockfile first, so a source edit does not reinstall dependencies.
COPY package.json package-lock.json* ./

# `npm ci` when a lockfile exists: it installs exactly the locked
# versions, which is the difference between a reproducible build and one
# that silently picks up a new minor release.
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

COPY . .

# Build-time configuration. Defaults match the compose setup; override
# per environment with --build-arg.
ARG VITE_API_BASE_URL=http://localhost:8000
ARG VITE_API_V1_PREFIX=/api/v1
ARG VITE_APP_NAME=ClauseLens
ARG VITE_APP_LONG_NAME="ClauseLens — Banking Compliance RAG"
ARG VITE_BRAND_PRIMARY=#0D9488
ARG VITE_BRAND_LOGO_GLYPH=CL
ARG VITE_SHOW_SYNTHETIC_DATA_BANNER=true
ARG VITE_ENABLE_DEVTOOLS=false

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_API_V1_PREFIX=$VITE_API_V1_PREFIX \
    VITE_APP_NAME=$VITE_APP_NAME \
    VITE_APP_LONG_NAME=$VITE_APP_LONG_NAME \
    VITE_BRAND_PRIMARY=$VITE_BRAND_PRIMARY \
    VITE_BRAND_LOGO_GLYPH=$VITE_BRAND_LOGO_GLYPH \
    VITE_SHOW_SYNTHETIC_DATA_BANNER=$VITE_SHOW_SYNTHETIC_DATA_BANNER \
    VITE_ENABLE_DEVTOOLS=$VITE_ENABLE_DEVTOOLS

# Lint and test before building. A broken bundle must not reach an image:
# catching it here costs seconds, catching it in a deployed container
# costs a rollback.
RUN npm run lint && npm run test:run && npm run build


# ── Stage 2: serve ─────────────────────────────────────────────────
FROM nginx:1.27-alpine AS runtime

# Drop nginx's default site so it cannot shadow ours.
RUN rm -f /etc/nginx/conf.d/default.conf

COPY nginx.conf /etc/nginx/conf.d/clauselens.conf
# The security-header snippet is included by every location in
# clauselens.conf, so it must land beside it.
COPY nginx-security-headers.conf /etc/nginx/conf.d/nginx-security-headers.conf
COPY --from=builder /build/dist /usr/share/nginx/html

# nginx needs a writable cache and pid path to run unprivileged.
RUN chown -R nginx:nginx /usr/share/nginx/html \
    && chown -R nginx:nginx /var/cache/nginx \
    && touch /var/run/nginx.pid \
    && chown nginx:nginx /var/run/nginx.pid

USER nginx
EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD wget -q --spider http://localhost/healthz || exit 1

CMD ["nginx", "-g", "daemon off;"]
