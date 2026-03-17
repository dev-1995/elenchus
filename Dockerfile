# Elenchus: multi-agent debate CLI and UI
# API keys must be passed via env at run time (e.g. -e OPENAI_API_KEY -e GOOGLE_API_KEY)
# Stage 1: build React UI
FROM node:20-alpine AS frontend
WORKDIR /app/ui
COPY ui/package.json ./
RUN npm install
COPY ui .
RUN npm run build

# Stage 2: Python app serving built UI
FROM python:3.12-slim

WORKDIR /app

# Install Python deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn

# Copy app, WSGI entrypoint; serve React build from stage 1
COPY wsgi.py .
COPY elenchus elenchus
COPY --from=frontend /app/ui/dist ./ui

# Default: run server only (serve UI; debate is triggered via CLI or future API)
# Override CMD to run a one-shot debate: e.g. docker run ... elenchus run "Your problem"
ENV FLASK_APP=elenchus.server
ENV PORT=8586
EXPOSE 8586

# Run gunicorn to serve the app (UI + /events SSE)
CMD ["gunicorn", "-b", "0.0.0.0:8586", "--timeout", "300", "wsgi:app"]
