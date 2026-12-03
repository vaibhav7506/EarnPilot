FROM ghcr.io/astral-sh/uv:0.11.16 AS uv

FROM node:22.17.0-bookworm-slim

RUN apt-get update \
    && apt-get install --yes --no-install-recommends ca-certificates git patch python3 python3-pip \
    && rm -rf /var/lib/apt/lists/* \
    && corepack enable \
    && groupadd --gid 65532 sandbox \
    && useradd --uid 65532 --gid 65532 --no-create-home --shell /usr/sbin/nologin sandbox

COPY --from=uv /uv /uvx /usr/local/bin/

USER 65532:65532
WORKDIR /workspace

ENV PATH="/workspace/.venv/bin:/usr/local/bin:/usr/bin:/bin"

CMD ["python3", "--version"]
