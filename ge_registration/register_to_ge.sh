#!/usr/bin/env bash
# Parameterized Gemini Enterprise (Sobi) & BigQuery Golden View Deployment Script.
# Run in Google Cloud Shell (or any machine with `gcloud` & `bq` authenticated).
#
# Usage:
#   source local_private/ge_registration.env
#   bash ge_registration/register_to_ge.sh [--deploy-mcp <service-name> <spec.json>] [--deploy-bq]
set -euo pipefail

: "${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT (e.g. via local_private/ge_registration.env)}"
: "${GOOGLE_CLOUD_PROJECT_NUMBER:?Set GOOGLE_CLOUD_PROJECT_NUMBER}"
: "${GOOGLE_CLOUD_LOCATION:=us-central1}"
: "${GEMINI_ENTERPRISE_APP_ID:=global-gemini-enterprise}"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$REPO_ROOT/local_private/ge_skill_zips"
mkdir -p "$DIST_DIR"

echo "=== 1. Packaging Certified Agent Skills (.zip) for Gemini Enterprise ==="
for skill_dir in "$REPO_ROOT"/skills/*; do
  if [ -f "$skill_dir/SKILL.md" ]; then
    name="$(basename "$skill_dir")"
    python3 "$REPO_ROOT/ge_registration/package_ge_skill.py" \
      --skill-dir "$skill_dir" \
      --out-zip "$DIST_DIR/${name}.zip"
  fi
done

echo ""
echo "=== 2. Discovering Gemini Enterprise Config ID (CID) ==="
ACCESS_TOKEN="$(gcloud auth print-access-token)"
WIDGET_URL="https://discoveryengine.googleapis.com/v1alpha/projects/${GOOGLE_CLOUD_PROJECT_NUMBER}/locations/global/collections/default_collection/engines/${GEMINI_ENTERPRISE_APP_ID}/widgetConfigs/default_search_widget_config"

CID="$(curl -sS -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
  "${WIDGET_URL}" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d.get("configId",""))')"

if [ -n "$CID" ]; then
  echo "Discovered Gemini Enterprise CID: ${CID}"
  echo "  -> Register Remote MCP Connectors: https://enterprise.gemini.google.com/cid/${CID}/customize/connectors"
  echo "  -> Upload Skill .zip Bundles:      https://enterprise.gemini.google.com/cid/${CID}/customize/skills"
  echo "  -> Manage Plugins:                 https://enterprise.gemini.google.com/cid/${CID}/customize/plugins"
else
  echo "Could not auto-read configId (verify Discovery Engine IAM access on ${GOOGLE_CLOUD_PROJECT})."
fi

if [[ "${1:-}" == "--deploy-mcp" ]]; then
  SERVICE_NAME="${2:?Provide Cloud Run service name}"
  SPEC_PATH="${3:?Provide path to partner spec JSON}"
  echo ""
  echo "=== 3. Deploying Remote HTTP MCP '${SERVICE_NAME}' to Cloud Run (${GOOGLE_CLOUD_PROJECT}/${GOOGLE_CLOUD_LOCATION}) ==="
  gcloud run deploy "${SERVICE_NAME}" \
    --project="${GOOGLE_CLOUD_PROJECT}" \
    --region="${GOOGLE_CLOUD_LOCATION}" \
    --source="${REPO_ROOT}" \
    --dockerfile="ge_registration/Dockerfile" \
    --set-build-env-vars="SPEC_SRC=${SPEC_PATH}" \
    --no-allow-unauthenticated
  SVC_URL="$(gcloud run services describe "${SERVICE_NAME}" --project="${GOOGLE_CLOUD_PROJECT}" --region="${GOOGLE_CLOUD_LOCATION}" --format='value(status.url)')"
  echo "Remote MCP Endpoint ready: ${SVC_URL}/mcp"
fi

if [[ "${1:-}" == "--deploy-bq" || "${4:-}" == "--deploy-bq" ]]; then
  export BQ_PROJECT="${BQ_PROJECT:-$GOOGLE_CLOUD_PROJECT}"
  export BQ_DATASET="${BQ_DATASET:-gf_swarm_golden}"
  echo ""
  echo "=== 4. Deploying BigQuery Golden Views into ${BQ_PROJECT}.${BQ_DATASET} ==="
  for sql in "$REPO_ROOT"/bigquery/0*.sql; do
    echo "Applying $(basename "$sql")..."
    envsubst < "$sql" | bq query --project_id="${BQ_PROJECT}" --use_legacy_sql=false
  done
  echo "BigQuery Golden Views deployed cleanly."
fi
