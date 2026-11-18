#!/bin/sh
# Build and deploy to Google Cloud Run. Prerequisites: gcloud installed and logged in,
# a project with billing set (`gcloud config set project <id>`).
# Keys are read from frontend/.env (VITE_CARTO_KEY) and backend/.env (ORS_API_KEY).
set -eu
cd "$(dirname "$0")"

REGION="${REGION:-europe-west1}"
SERVICE="${SERVICE:-opticare-sandbox}"
PROJECT="$(gcloud config get-value project 2>/dev/null)"
[ -n "$PROJECT" ] || { echo "Set a project first: gcloud config set project <id>"; exit 1; }
IMAGE="$REGION-docker.pkg.dev/$PROJECT/opticare/$SERVICE"

envval() { [ -f "$1" ] && grep "^$2=" "$1" | tail -1 | cut -d= -f2- | tr -d '"' || true; }
CARTO="$(envval frontend/.env VITE_CARTO_KEY)"
ORS="$(envval backend/.env ORS_API_KEY)"
[ -n "$CARTO" ] || echo "warning: VITE_CARTO_KEY is empty; map tiles will not load"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
gcloud artifacts repositories describe opticare --location "$REGION" >/dev/null 2>&1 ||
  gcloud artifacts repositories create opticare --repository-format docker --location "$REGION"

gcloud builds submit --config cloudbuild.yaml \
  --substitutions "_VITE_CARTO_KEY=$CARTO,_IMAGE=$IMAGE"

# One instance at most: keeps cost at zero-ish and the in-memory rate limit meaningful.
gcloud run deploy "$SERVICE" --image "$IMAGE" --region "$REGION" \
  --allow-unauthenticated --cpu 2 --memory 1Gi --concurrency 8 \
  --min-instances 0 --max-instances 1 --timeout 60 \
  --set-env-vars "ORS_API_KEY=$ORS"
