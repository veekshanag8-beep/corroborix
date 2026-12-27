# The demo shipment platform. It shares no code with Corroborix.
FROM python:3.11.11-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN python -m pip install fastapi==0.115.6 uvicorn==0.34.0
COPY platform_demo ./platform_demo
RUN useradd --system --uid 10002 platform && mkdir /data && chown platform /data
USER platform
ENTRYPOINT ["python", "-m"]
