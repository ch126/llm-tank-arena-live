FROM node:22-alpine

WORKDIR /app

# Expect build context at repo root:
#   docker build -f arena-app/Dockerfile -t tank-arena .
COPY arena-app/package*.json ./
RUN npm ci --omit=dev

COPY game.js ./game.js
COPY arena-app/server ./server
COPY arena-app/public ./public
COPY arena-app/docs ./docs

ENV NODE_ENV=production
ENV PORT=8080

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
  CMD wget -qO- http://127.0.0.1:${PORT}/healthz || exit 1

CMD ["node", "server/index.js"]
