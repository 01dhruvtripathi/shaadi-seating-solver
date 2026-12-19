#!/usr/bin/env bash
set -euo pipefail

# Shaadi Seating Solver — Post-judging teardown script (NOT run automatically).
# Deletes ONLY the SAM stack 'shaadi-seating-solver' and the single Amplify app
# recorded in LIVE_LOG.md (or passed via AMPLIFY_APP_ID) in region ap-south-1.

REGION="ap-south-1"
STACK_NAME="${STACK_NAME:-shaadi-seating-solver}"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LIVE_LOG="${REPO_ROOT}/LIVE_LOG.md"

AMPLIFY_APP_ID="${AMPLIFY_APP_ID:-}"
if [[ -z "${AMPLIFY_APP_ID}" && -f "${LIVE_LOG}" ]]; then
  parsed_id="$(grep -E '^\- \*\*Amplify App ID:\*\*' "${LIVE_LOG}" | head -n 1 | sed -E 's/.*`([^`]+)`.*/\1/' || true)"
  if [[ -n "${parsed_id}" && "${parsed_id}" != "BLOCKED" ]]; then
    AMPLIFY_APP_ID="${parsed_id}"
  fi
fi

echo "=== Shaadi Seating Solver Teardown Plan ==="
echo "  Region:         ${REGION}"
echo "  SAM Stack:      ${STACK_NAME}"
if [[ -n "${AMPLIFY_APP_ID}" ]]; then
  echo "  Amplify App ID: ${AMPLIFY_APP_ID}"
else
  echo "  Amplify App ID: (none set — Amplify app will be skipped)"
fi
echo ""
echo "WARNING: This permanently deletes the DynamoDB table, logs, schedules, dashboard, alarms, and hosted app."
read -r -p "Type DELETE to confirm teardown: " CONFIRM
if [[ "${CONFIRM}" != "DELETE" ]]; then
  echo "Aborted. Nothing deleted."
  exit 1
fi

if ! command -v aws >/dev/null 2>&1; then
  echo "ERROR: AWS CLI ('aws') not found on PATH." >&2
  exit 1
fi

SAM_BIN="sam"
if ! command -v sam >/dev/null 2>&1; then
  if [[ -f "/c/Program Files/Amazon/AWSSAMCLI/bin/sam.cmd" ]]; then
    SAM_BIN="/c/Program Files/Amazon/AWSSAMCLI/bin/sam.cmd"
  else
    echo "ERROR: AWS SAM CLI ('sam') not found." >&2
    exit 1
  fi
fi

echo "==> Deleting SAM stack '${STACK_NAME}' in ${REGION}..."
"${SAM_BIN}" delete --stack-name "${STACK_NAME}" --region "${REGION}" --no-prompts

if [[ -n "${AMPLIFY_APP_ID}" ]]; then
  echo "==> Deleting Amplify app '${AMPLIFY_APP_ID}' in ${REGION}..."
  aws amplify delete-app --app-id "${AMPLIFY_APP_ID}" --region "${REGION}"
fi

echo "==> Teardown complete. Double-check AWS Billing & Cost Management console for zero remaining resources."
