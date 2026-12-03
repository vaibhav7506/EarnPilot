FROM python:3.13.5-slim-bookworm

ARG EARNPILOT_VERSION=unknown
LABEL org.opencontainers.image.title="EarnPilot disposable runner" \
      org.opencontainers.image.version="${EARNPILOT_VERSION}"

RUN apt-get update \
    && apt-get install --yes --no-install-recommends bubblewrap ca-certificates patch \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 65532 --shell /usr/sbin/nologin runner

WORKDIR /opt/earnpilot
COPY services/worker/worker/production_runner.py /opt/earnpilot/production_runner.py
RUN chown -R root:root /opt/earnpilot && chmod -R go-w /opt/earnpilot

USER 65532:65532
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
ENTRYPOINT ["python", "/opt/earnpilot/production_runner.py"]
