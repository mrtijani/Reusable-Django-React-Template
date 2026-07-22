# syntax=docker/dockerfile:1
FROM node:26-slim

# Debian slim, not Alpine: musl breaks native builds and Playwright does not
# support Alpine.
ENV PNPM_HOME=/pnpm \
    PATH="/pnpm:$PATH"
# node:26-slim no longer bundles corepack (removed from Node 25+); install it
# explicitly before enabling.
RUN npm install -g corepack@latest && corepack enable

WORKDIR /app

COPY package.json pnpm-lock.yaml* pnpm-workspace.yaml* ./
RUN --mount=type=cache,id=pnpm,target=/pnpm/store \
    pnpm install --frozen-lockfile

COPY . /app

EXPOSE 5173

CMD ["pnpm", "dev"]
