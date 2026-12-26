FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    FASTEMBED_CACHE_PATH=/home/appuser/.cache/fastembed

WORKDIR /app

# Install minimal system dependencies for healthchecks & psycopg
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src/ ./src/
COPY db/ ./db/
COPY knowledge_base/ ./knowledge_base/
COPY tests/ ./tests/

RUN pip install --no-cache-dir --no-deps -e .

# Non-root user for container hardening (with writable fastembed cache dir)
RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /home/appuser/.cache/fastembed \
    && chown -R appuser:appuser /app /home/appuser/.cache
USER appuser

EXPOSE 8000 8001

CMD ["uvicorn", "helpdesk.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
