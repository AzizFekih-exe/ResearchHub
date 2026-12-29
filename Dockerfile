FROM node:22-bookworm-slim AS ui
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 APP_ENV=production
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY checksums.txt fetch.py ./
RUN python fetch.py && useradd -m appuser
COPY app.py web_security.py assistant_service.py database.py corpus.py engine.py enhanced_engine.py topics.py ./
COPY results/quality.csv results/enhanced_test.csv results/enhanced_selection.json results/enhanced_validation.csv ./results/
COPY --from=ui /build/dist ./dist/
USER appuser
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log --limit-concurrency 32"]
