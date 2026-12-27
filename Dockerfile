# Corroborix: the dashboard is built first, then served by the API from one image.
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
# Add the optional Claude planner with: docker compose build --build-arg EXTRAS="[model]"
ARG EXTRAS=""
RUN python -m pip install ".${EXTRAS}"
COPY backend/examples ./examples
COPY backend/fixtures ./fixtures
COPY --from=dashboard /build/dist ./dashboard
RUN useradd --system --uid 10001 corroborix && mkdir /data && chown corroborix /data
USER corroborix
ENV CORROBORIX_CASES_DIR=/data CORROBORIX_STATIC_DIR=/app/dashboard
EXPOSE 8000
HEALTHCHECK --interval=5s --timeout=3s --start-period=10s --retries=6 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"]
CMD ["python", "-m", "uvicorn", "corroborix.api.app:app", "--host", "0.0.0.0", "--port", "8000", "--log-level", "warning"]
