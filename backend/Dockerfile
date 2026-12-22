# Nexora Backend Dockerfile (non-root container per AC-PLT-12)
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Create non-root runtime user
RUN groupadd --gid 10001 nexora \
    && useradd --uid 10001 --gid 10001 --shell /usr/sbin/nologin --create-home nexora

WORKDIR /app

# Install runtime dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source
COPY --chown=nexora:nexora app ./app
COPY --chown=nexora:nexora migrations ./migrations
COPY --chown=nexora:nexora alembic.ini pyproject.toml ./

USER nexora

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
