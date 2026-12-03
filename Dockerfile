# Single-service image: the API also serves the built website.
# Used by Render (render.yaml). Docker Compose uses backend/ and frontend/ images instead.

FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/ .
RUN npx tsc -b && npx vite build

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/alembic.ini .
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY --from=web /web/dist ./static

RUN useradd --create-home --uid 10001 appuser
USER appuser

# Render sets PORT; it is 8000 elsewhere.
EXPOSE 8000
# Apply database migrations, create the first admin if ADMIN_USERNAME/ADMIN_PASSWORD are set, then start. The hosting proxy terminates HTTPS, so trust its forwarded headers.
CMD ["sh", "-c", "python -m alembic upgrade head && python -m app.bootstrap_admin && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
