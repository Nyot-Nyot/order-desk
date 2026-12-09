# syntax=docker/dockerfile:1
# Production image for the OrderDesk WhatsApp Web bridge (zero-cost demo transport).
FROM node:22-alpine AS base

ENV NODE_ENV=production \
    NPM_CONFIG_UPDATE_NOTIFIER=false \
    NPM_CONFIG_FUND=false

WORKDIR /app

COPY apps/whatsapp-bridge/package.json apps/whatsapp-bridge/package-lock.json* ./
RUN npm install --omit=dev --no-audit --no-fund

COPY apps/whatsapp-bridge/src ./src

RUN mkdir -p /app/session \
    && addgroup -g 10002 -S bridge \
    && adduser -u 10002 -S bridge -G bridge \
    && chown -R bridge:bridge /app
USER bridge

ENV BRIDGE_HOST=0.0.0.0 \
    BRIDGE_PORT=8787 \
    BRIDGE_SESSION_DIR=/app/session

EXPOSE 8787

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD node -e "fetch('http://127.0.0.1:'+(process.env.BRIDGE_PORT||8787)+'/health').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"

CMD ["node", "src/index.js"]
