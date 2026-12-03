FROM node:22.12-bookworm-slim AS dependencies

RUN npm install --global pnpm@10.34.1
WORKDIR /workspace

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml tsconfig.base.json ./
COPY apps/web/package.json apps/web/package.json
COPY packages/config/package.json packages/config/package.json
COPY packages/openapi-client/package.json packages/openapi-client/package.json
RUN pnpm config set network-concurrency 4 && pnpm config set fetch-retries 5 && pnpm config set fetch-retry-mintimeout 20000 && pnpm config set fetch-retry-maxtimeout 120000 && pnpm config set fetch-timeout 120000 && pnpm install --frozen-lockfile

FROM dependencies AS source
COPY apps/web apps/web
COPY packages/config packages/config
COPY packages/openapi-client packages/openapi-client

FROM source AS cloudflare-build
ENV APP_ENV=development \
    APP_VERSION=phase3-container-build \
    API_BASE_URL=http://127.0.0.1:8080 \
    APP_BASE_URL=http://127.0.0.1:3000 \
    GITHUB_APP_CLIENT_ID=build-placeholder \
    GITHUB_APP_CLIENT_SECRET=build-placeholder \
    GITHUB_ADMIN_USER_ID=1 \
    AUTH_SESSION_SECRET=build-only-placeholder-32-characters \
    API_AUTH_SECRET=build-only-api-placeholder-32-characters \
    LOG_LEVEL=INFO
RUN pnpm --filter @earnpilot/web build:cloudflare

FROM source AS development
EXPOSE 3000
CMD ["pnpm", "--filter", "@earnpilot/web", "dev", "--hostname", "0.0.0.0"]

