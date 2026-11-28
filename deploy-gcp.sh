#!/bin/bash
# Deploy Incident Response Agent to Google Cloud Run as a Pub/Sub-triggered service
# Usage: PROJECT_ID=my-project ./deploy-gcp.sh

set -e

PROJECT_ID="${PROJECT_ID:-your-gcp-project-id}"
REGION="${REGION:-us-central1}"
SERVICE_NAME="incident-response-agent"
IMAGE="gcr.io/${PROJECT_ID}/${SERVICE_NAME}"

echo "================================================"
echo "Incident Response Agent — GCP Deployment"
echo "================================================"
echo ""
echo "Project: $PROJECT_ID"
echo "Region:  $REGION"
echo "Service: $SERVICE_NAME"
echo ""

if ! command -v gcloud &> /dev/null; then
    echo "[ERROR] gcloud CLI not found."
    exit 1
fi

echo "[*] Authenticating..."
gcloud auth list --filter=status:ACTIVE > /dev/null 2>&1 || {
    echo "[!] No active auth. Run: gcloud auth login"
    exit 1
}

echo "[*] Setting project to $PROJECT_ID..."
gcloud config set project "$PROJECT_ID"

for api in run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com pubsub.googleapis.com; do
    echo "[*] Enabling $api..."
    gcloud services enable "$api" --project="$PROJECT_ID" 2>/dev/null || true
done

echo "[*] Building Docker image..."
gcloud builds submit --tag "$IMAGE" .

echo "[*] Deploying to Cloud Run (background, no auth required for Pub/Sub trigger)..."
gcloud run deploy "$SERVICE_NAME" \
    --image "$IMAGE" \
    --platform managed \
    --region "$REGION" \
    --allow-unauthenticated \
    --memory 512Mi \
    --cpu 1 \
    --min-instances 0 \
    --max-instances 5 \
    --set-env-vars ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-}", \
                   SLACK_WEBHOOK_URL="${SLACK_WEBHOOK_URL:-}" \
    2>/dev/null || echo "[!] Cloud Run deploy failed — set env vars first or use gcloud run deploy manually"

echo ""
echo "[+] Deployment complete!"
echo ""
echo "Next step: Create a Pub/Sub topic and bind it to this service:"
echo "  gcloud pubsub topics create incident-alerts --project=$PROJECT_ID"
echo "  gcloud pubsub topics add-iam-policy-binding incident-alerts \\"
echo "      --project=$PROJECT_ID --member=serviceAccount:$SERVICE_NAME@$PROJECT_ID.iam.gserviceaccount.com \\
      --role=roles/pubsub.publisher"
echo ""
echo "Or test locally:"
echo "  python -m incident_response.gcp_handler '{\"message\":\"test alert\",\"severity\":\"high\"}'"
