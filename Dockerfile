# One image for Google Cloud Run: the static frontend is served by the FastAPI app.

FROM node:22-slim AS frontend
WORKDIR /src
COPY data ./data
COPY frontend/package.json frontend/package-lock.json ./frontend/
RUN cd frontend && npm ci
COPY frontend ./frontend
# Public CARTO basemap key, passed as a build arg (see cloudbuild.yaml).
ARG VITE_CARTO_KEY=""
ENV VITE_CARTO_KEY=$VITE_CARTO_KEY
RUN cd frontend && npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.9.5 /uv /usr/local/bin/uv
RUN useradd -m -u 1000 user
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/app ./app
COPY --from=frontend /src/frontend/build ./static
RUN chown -R user /app
USER user

ENV PATH="/app/.venv/bin:$PATH" \
    STATIC_DIR=/app/static \
    SOLVE_RATE_PER_MIN=6 \
    MAX_CONCURRENT_SOLVES=2 \
    PORT=8080
EXPOSE 8080
# Cloud Run sets PORT. ORS_API_KEY is a runtime env var (optional).
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
