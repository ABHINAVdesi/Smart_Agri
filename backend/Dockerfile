FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app/backend

COPY backend/requirements.txt backend/requirements-postgres.txt ./
RUN pip install --no-cache-dir -r requirements-postgres.txt -r requirements-ml.txt \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/backend/storage/uploads \
    && chown -R appuser:appuser /app/backend

COPY backend/app ./app
COPY ml /app/ml
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
