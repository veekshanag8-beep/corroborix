# The public demo: the dashboard with cases already investigated. No live services run here.
# Build from the repository root:  docker build -f deploy/hosted/Dockerfile -t corroborix-hosted .
FROM node:22.12.0-bookworm-slim AS dashboard
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_DATA_MODE=api VITE_API_BASE_URL=""
RUN npm run build

FROM python:3.11.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY backend/pyproject.toml backend/README.md ./
COPY backend/corroborix ./corroborix
RUN python -m pip install .
COPY backend/examples ./examples
COPY backend/fixtures ./fixtures
COPY examples/incidents ./incidents
COPY deploy/hosted/live-slowdown.zip ./incidents/
COPY deploy/hosted/start.sh ./
COPY --from=dashboard /build/dist ./dashboard
RUN useradd --system --uid 10001 corroborix && mkdir /data && chown corroborix /data
USER corroborix
ENV CORROBORIX_CASES_DIR=/data CORROBORIX_STATIC_DIR=/app/dashboard
# The Level 1 pages show the recorded sample run instead of staying empty.
ENV CORROBORIX_ARTIFACT_DIR=/app/examples/sample_run
# Investigated while building, so a free server only has to show them. The newest is listed first.
RUN set -e; for name in too-little-evidence instruction-in-a-log false-alarm-load-test two-incidents two-hop-column-dropped.zip live-slowdown.zip; do \
      corroborix investigate "incidents/$name" > /dev/null; done
EXPOSE 8000
CMD ["sh", "/app/start.sh"]
