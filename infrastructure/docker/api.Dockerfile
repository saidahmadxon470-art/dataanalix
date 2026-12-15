# Local development image. A production image belongs to the deployment phase.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /srv/services/api

COPY services/api/pyproject.toml services/api/constraints.txt ./
COPY services/api/app ./app
COPY services/api/knowledge ./knowledge
COPY analysis-engine /srv/analysis-engine
RUN pip install --no-cache-dir -c constraints.txt -e /srv/analysis-engine -e .

# `docker compose watch` needs the container user to own the synced files.
RUN useradd --create-home app && chown -R app:app app
USER app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
