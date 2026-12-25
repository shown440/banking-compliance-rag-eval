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
FROM node:22-alpine AS builder

WORKDIR /build

# Lockfile first, so a source edit does not reinstall dependencies.
COPY package.json package-lock.json* ./

# `npm ci` when a lockfile exists: it installs exactly the locked
# versions, which is the difference between a reproducible build and one
# that silently picks up a new minor release.
RUN if [ -f package-lock.json ]; then npm ci; else npm install; fi

COPY . .

# Build-time configuration. Every ARG is EMPTY by design: the defaults
# live in exactly one place, `src/shared/config/environment.js`, whose
# `read()` treats an empty value as absent and falls back to them. A
# second copy here was a real defect — the brand colour was corrected in
# the module and in `.env`, but the copy on this line kept its old value,
# so every image built from this file served a palette that fails WCAG
# 2.1 AA contrast while `npm run build` on a laptop was correct.
# Override any of them per environment with --build-arg.
#
# প্রতিটা ARG ইচ্ছে করেই ফাঁকা: default-এর একমাত্র জায়গা
# `environment.js`, আর তার `read()` ফাঁকা মানকে "নেই" ধরে default-এ
# ফিরে যায়। এখানে দ্বিতীয় কপি রাখাই আগে bug হয়েছিল — brand রং module
# আর `.env`-এ ঠিক হলেও এই লাইনের কপি পুরোনোই থেকে গিয়েছিল, ফলে image
# থেকে চালানো UI-তে contrast WCAG AA পেরোত না।
ARG VITE_API_BASE_URL=
ARG VITE_API_V1_PREFIX=
ARG VITE_APP_NAME=
ARG VITE_APP_LONG_NAME=
ARG VITE_BRAND_PRIMARY=
ARG VITE_BRAND_PRIMARY_HOVER=
ARG VITE_BRAND_LOGO_GLYPH=
ARG VITE_SHOW_SYNTHETIC_DATA_BANNER=
ARG VITE_ENABLE_DEVTOOLS=

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_API_V1_PREFIX=$VITE_API_V1_PREFIX \
    VITE_APP_NAME=$VITE_APP_NAME \
    VITE_APP_LONG_NAME=$VITE_APP_LONG_NAME \
    VITE_BRAND_PRIMARY=$VITE_BRAND_PRIMARY \
    VITE_BRAND_PRIMARY_HOVER=$VITE_BRAND_PRIMARY_HOVER \
    VITE_BRAND_LOGO_GLYPH=$VITE_BRAND_LOGO_GLYPH \
    VITE_SHOW_SYNTHETIC_DATA_BANNER=$VITE_SHOW_SYNTHETIC_DATA_BANNER \
    VITE_ENABLE_DEVTOOLS=$VITE_ENABLE_DEVTOOLS

# Lint and test before building. A broken bundle must not reach an image:
# catching it here costs seconds, catching it in a deployed container
# costs a rollback.
RUN npm run lint && npm run test:run && npm run build

# The served CSP must name the same API origin the bundle was compiled
# with, so it is substituted here from the one value both sides already
# depend on. The default comes out of `environment.js` rather than being
# retyped, so there is still exactly one place that decides it, and the
# build fails if the placeholder is gone — a CSP that silently blocks
# the API is a dead application with a console message for a diagnosis.
#
# পরিবেশিত CSP-তে ঠিক সেই API origin থাকতে হবে যেটা দিয়ে bundle তৈরি
# হয়েছে, তাই এখানেই বসিয়ে দেওয়া হচ্ছে। default আসে `environment.js`
# থেকেই — আবার লেখা হয় না, তাই সিদ্ধান্তের জায়গা একটাই।
RUN API_ORIGIN="$(node scripts/resolve_api_origin.mjs)" \
    && grep -q '__API_ORIGIN__' nginx-security-headers.conf \
    && sed "s|__API_ORIGIN__|$API_ORIGIN|" nginx-security-headers.conf > /build/security-headers.conf \
    && grep -q "connect-src 'self' $API_ORIGIN;" /build/security-headers.conf


# ── Stage 2: serve ─────────────────────────────────────────────────
FROM nginx:1.27-alpine AS runtime

# Drop nginx's default site so it cannot shadow ours.
RUN rm -f /etc/nginx/conf.d/default.conf

COPY nginx.conf /etc/nginx/conf.d/clauselens.conf
# The security-header snippet is included by every location in
# clauselens.conf, so it must land beside it. It comes from the build
# stage, not from the context, because its CSP has the API origin
# substituted into it there.
COPY --from=builder /build/security-headers.conf /etc/nginx/conf.d/nginx-security-headers.conf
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
