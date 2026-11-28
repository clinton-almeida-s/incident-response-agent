# GCP Incident Response Agent — Cloud Function Deployment
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install functions-framework>=3.0.0 2>/dev/null || true

COPY . .

# Functions Framework entry point for local testing and Cloud Run
ENTRYPOINT ["functions-framework", "--target=handle_pubsub"]

# Expose default functions-framework port
EXPOSE 8080
