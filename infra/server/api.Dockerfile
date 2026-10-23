FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY backend/requirements.txt backend/requirements.lock /app/backend/
RUN --mount=type=cache,target=/root/.cache/pip pip install -r backend/requirements.txt -c backend/requirements.lock
COPY backend /app/backend
CMD ["uvicorn", "backend.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log", "--no-proxy-headers"]
