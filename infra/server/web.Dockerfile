FROM node:22.22.0-bookworm-slim AS build
WORKDIR /app
COPY package.json package-lock.json tsconfig.json ./
RUN ELECTRON_SKIP_BINARY_DOWNLOAD=1 npm ci
COPY frontend ./frontend
RUN npm run build
FROM caddy:2.10.2-alpine
COPY --from=build /app/frontend/dist /srv
COPY infra/server/Caddyfile /etc/caddy/Caddyfile
