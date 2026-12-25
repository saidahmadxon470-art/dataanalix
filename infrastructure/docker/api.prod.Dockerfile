# Production API image. Build from the repository root:
#   docker build -f infrastructure/docker/api.prod.Dockerfile -t dataanalix-api:<tag> .
# Run ONE process of it on a server (docs/deployment.md: the preview cache and the heavy-job
# limits live in the process).
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    APP_ENV=production LOG_FORMAT=json PREVIEW_CACHE_DIR=/var/cache/dataanalix
WORKDIR /srv/services/api

COPY services/api/pyproject.toml services/api/constraints.txt ./
COPY services/api/app ./app
COPY services/api/knowledge ./knowledge
COPY analysis-engine /srv/analysis-engine
# The packages are installed from these folders; the code finds its data files beside them.
RUN pip install --no-cache-dir -c constraints.txt -e /srv/analysis-engine -e .

# Not root. The cache folder is the only place the API writes (copies of uploaded files).
RUN useradd --create-home --uid 10001 app \
    && mkdir -p /var/cache/dataanalix \
    && chown -R app:app /var/cache/dataanalix
USER app

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=4 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2)"
# One worker, on purpose. --no-access-log: the application logs what matters, and the access log
# would carry user and file ids in addresses.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--no-access-log", "--timeout-keep-alive", "30", "--timeout-graceful-shutdown", "25"]
