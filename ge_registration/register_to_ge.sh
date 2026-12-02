#!/usr/bin/env bash
# Parameterized Gemini Enterprise (Sobi) & BigQuery Golden View Deployment Script.
# Works on Cloudtop (with `google-cloud-cli` + ADC) or Google Cloud Shell.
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

if ! command -v gcloud >/dev/null 2>&1; then
  echo ""
  echo "ERROR: 'gcloud' is not installed on this machine."
  echo "  -> On Cloudtop: run 'sudo apt-get update && sudo apt-get install -y google-cloud-cli && gcloud auth login'"
  echo "  -> Or run this script in Google Cloud Shell (https://shell.cloud.google.com)."
  exit 1
fi

# Prefer ADC token on Cloudtop because `gcloud auth print-access-token` is CBA/mTLS-bound
# and rejected by direct REST/curl calls with ACCESS_TOKEN_TYPE_UNSUPPORTED.
ACCESS_TOKEN=""
if ACCESS_TOKEN="$(gcloud auth application-default print-access-token 2>/dev/null)"; then
  TOKEN_SRC="ADC"
else
  echo ""
  echo "NOTE: Application Default Credentials (ADC) are not configured yet."
  echo "      On Cloudtop (CBA-enforced), REST calls to Discovery Engine and BigQuery require ADC."
  echo "      Run once in your terminal:"
  echo "        gcloud auth application-default login --no-launch-browser"
  echo "        gcloud auth application-default set-quota-project ${GOOGLE_CLOUD_PROJECT}"
  echo ""
  ACCESS_TOKEN="$(gcloud auth print-access-token 2>/dev/null || true)"
  TOKEN_SRC="gcloud_cba"
fi

echo ""
echo "=== 2. Discovering Gemini Enterprise Config ID (CID) [token=${TOKEN_SRC}] ==="
WIDGET_URL="https://discoveryengine.googleapis.com/v1alpha/projects/${GOOGLE_CLOUD_PROJECT_NUMBER}/locations/global/collections/default_collection/engines/${GEMINI_ENTERPRISE_APP_ID}/widgetConfigs/default_search_widget_config"

RAW_WIDGET="$(curl -sS -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
  "${WIDGET_URL}" || true)"

CID="$(printf '%s' "${RAW_WIDGET}" | python3 -c 'import json,sys
try:
  d = json.load(sys.stdin)
  print(d.get("configId", ""))
except Exception:
  pass' || true)"

if [ -n "$CID" ]; then
  echo "Discovered Gemini Enterprise CID: ${CID}"
  echo "  -> Register Remote MCP Connectors: https://enterprise.gemini.google.com/cid/${CID}/customize/connectors"
  echo "  -> Upload Skill .zip Bundles:      https://enterprise.gemini.google.com/cid/${CID}/customize/skills"
  echo "  -> Manage Plugins:                 https://enterprise.gemini.google.com/cid/${CID}/customize/plugins"
else
  echo "Could not auto-read configId from ${GEMINI_ENTERPRISE_APP_ID}."
  printf '%s' "${RAW_WIDGET}" | python3 -c 'import json,sys
try:
  err = json.load(sys.stdin).get("error", {})
  if err:
    print(f"  API response: HTTP {err.get(\"code\")} {err.get(\"status\")} — {err.get(\"message\")}")
except Exception:
  pass' || true
fi

if [[ "${1:-}" == "--deploy-mcp" ]]; then
  SERVICE_NAME="${2:?Provide Cloud Run service name}"
  SPEC_PATH="${3:?Provide path to partner spec JSON}"
  [[ "$SPEC_PATH" = /* ]] || SPEC_PATH="${REPO_ROOT}/${SPEC_PATH}"

  echo ""
  echo "=== 3. Staging & Deploying Remote HTTP MCP '${SERVICE_NAME}' to Cloud Run (${GOOGLE_CLOUD_PROJECT}/${GOOGLE_CLOUD_LOCATION}) ==="
  BUILD_DIR="$(mktemp -d)"
  trap 'rm -rf "$BUILD_DIR"' EXIT
  cp "$REPO_ROOT/ge_registration/mcp_http_server.py" "$BUILD_DIR/mcp_http_server.py"
  cp "$SPEC_PATH" "$BUILD_DIR/spec.json"
  cat > "$BUILD_DIR/Dockerfile" <<'DOCKEREOF'
FROM python:3.12-slim
WORKDIR /app
COPY mcp_http_server.py /app/mcp_http_server.py
COPY spec.json /app/spec.json
ENV MCP_SPEC_PATH=/app/spec.json
ENV PORT=8080
EXPOSE 8080
CMD ["python3", "/app/mcp_http_server.py"]
DOCKEREOF

  gcloud run deploy "${SERVICE_NAME}" \
    --project="${GOOGLE_CLOUD_PROJECT}" \
    --region="${GOOGLE_CLOUD_LOCATION}" \
    --source="${BUILD_DIR}" \
    --no-allow-unauthenticated
  SVC_URL="$(gcloud run services describe "${SERVICE_NAME}" --project="${GOOGLE_CLOUD_PROJECT}" --region="${GOOGLE_CLOUD_LOCATION}" --format='value(status.url)')"
  echo "Remote MCP Endpoint ready: ${SVC_URL}/mcp"
fi

if [[ "${1:-}" == "--deploy-bq" || "${4:-}" == "--deploy-bq" ]]; then
  export BQ_PROJECT="${BQ_PROJECT:-$GOOGLE_CLOUD_PROJECT}"
  export BQ_DATASET="${BQ_DATASET:-gf_swarm_golden}"
  echo ""
  echo "=== 4. Deploying BigQuery Golden Views into ${BQ_PROJECT}.${BQ_DATASET} [token=${TOKEN_SRC}] ==="
  if [ "$TOKEN_SRC" != "ADC" ]; then
    echo "ERROR: Run 'gcloud auth application-default login --no-launch-browser' first so BigQuery REST calls succeed on CBA Cloudtops."
    exit 1
  fi
  for sql in "$REPO_ROOT"/bigquery/0*.sql; do
    echo "Applying $(basename "$sql")..."
    python3 - "$sql" "$BQ_PROJECT" "$BQ_DATASET" "$ACCESS_TOKEN" <<'PYEOF'
import json, pathlib, sys, urllib.error, urllib.request
sql_path, project, dataset, token = sys.argv[1:5]
query = (
    pathlib.Path(sql_path)
    .read_text(encoding="utf-8")
    .replace("${BQ_PROJECT}", project)
    .replace("${BQ_DATASET}", dataset)
)
url = f"https://bigquery.googleapis.com/bigquery/v2/projects/{project}/queries"
body = json.dumps({"query": query, "useLegacySql": False, "timeoutMs": 60000}).encode("utf-8")
req = urllib.request.Request(
    url,
    data=body,
    method="POST",
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Goog-User-Project": project,
    },
)
try:
    with urllib.request.urlopen(req, timeout=65) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        print(f"  [OK] jobComplete={res.get('jobComplete')} jobId={res.get('jobReference', {}).get('jobId')}")
except urllib.error.HTTPError as e:
    err_body = e.read().decode("utf-8", errors="replace")
    print(f"  [FAIL] HTTP {e.code}: {err_body[:500]}", file=sys.stderr)
    sys.exit(1)
PYEOF
  done
  echo "BigQuery Golden Views deployed cleanly."
fi
