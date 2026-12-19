#!/usr/bin/env bash
set -euo pipefail

# Shaadi Seating Solver backend deploy script.
# Region is strictly locked to ap-south-1.

REGION="ap-south-1"
STACK_NAME="shaadi-seating-solver"
SOLVE_RESERVED_CONCURRENCY="${SOLVE_RESERVED_CONCURRENCY:-5}"
DEFAULT_ALLOWED_ORIGINS="http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173"
ALLOWED_ORIGINS="${ALLOWED_ORIGINS:-${DEFAULT_ALLOWED_ORIGINS}}"
STAGE_NAME="${STAGE_NAME:-\$default}"

if [[ -n "${AMPLIFY_ORIGIN:-}" ]]; then
  # Normalize trailing slash on Amplify origin and avoid duplicate entries.
  CLEAN_AMPLIFY="${AMPLIFY_ORIGIN%/}"
  if [[ ",${ALLOWED_ORIGINS}," != *",${CLEAN_AMPLIFY},"* ]]; then
    ALLOWED_ORIGINS="${ALLOWED_ORIGINS},${CLEAN_AMPLIFY}"
  fi
fi

# Reject wildcard CORS origins to enforce strict allowlist hardening.
if [[ ",${ALLOWED_ORIGINS}," == *",*,"* || "${ALLOWED_ORIGINS}" == "*" ]]; then
  echo "ERROR: Wildcard '*' is not allowed in ALLOWED_ORIGINS. Provide explicit comma-separated origins." >&2
  exit 1
fi

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="${REPO_ROOT}/backend"
TEMPLATE_FILE="${BACKEND_DIR}/template.yaml"
BUILD_DIR="${BACKEND_DIR}/.aws-sam/build"
BUILT_TEMPLATE="${BUILD_DIR}/template.yaml"

pick_python() {
  if command -v python3.12 >/dev/null 2>&1; then
    echo "python3.12"
  elif command -v py >/dev/null 2>&1 && py -3.12 -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)" >/dev/null 2>&1; then
    echo "py -3.12"
  elif command -v python3 >/dev/null 2>&1; then
    echo "python3"
  elif command -v python >/dev/null 2>&1; then
    echo "python"
  else
    echo ""
  fi
}

pick_sam() {
  if command -v sam >/dev/null 2>&1; then
    echo "sam"
  elif [[ -f "/c/Program Files/Amazon/AWSSAMCLI/bin/sam.cmd" ]]; then
    echo "/c/Program Files/Amazon/AWSSAMCLI/bin/sam.cmd"
  else
    echo ""
  fi
}

PYTHON_CMD="$(pick_python)"
if [[ -z "${PYTHON_CMD}" ]]; then
  echo "ERROR: Python interpreter not found (expected python3.12 or py -3.12)." >&2
  exit 1
fi

echo "==> Staging backend into backend/dist_src/ using: ${PYTHON_CMD}"
# shellcheck disable=SC2086
${PYTHON_CMD} "${REPO_ROOT}/scripts/stage_backend.py"

if ! command -v aws >/dev/null 2>&1; then
  echo "ERROR: AWS CLI ('aws') not found on PATH." >&2
  exit 1
fi

SAM_BIN="$(pick_sam)"
if [[ -z "${SAM_BIN}" ]]; then
  echo "ERROR: AWS SAM CLI ('sam') not found on PATH." >&2
  exit 1
fi

echo "==> Checking AWS credentials (region: ${REGION})"
if ! aws sts get-caller-identity --region "${REGION}" >/dev/null 2>&1; then
  echo "ERROR: AWS credentials are missing, expired, or invalid. Configure AWS SSO/profile/env vars and retry." >&2
  exit 1
fi
echo "    AWS credentials verified."

echo "==> Validating SAM template (with --lint)"
"${SAM_BIN}" validate --lint --template "${TEMPLATE_FILE}" --region "${REGION}"

BUILD_ARGS=(--template "${TEMPLATE_FILE}" --build-dir "${BUILD_DIR}")
if command -v python3.12 >/dev/null 2>&1; then
  echo "==> Building with local python3.12 runtime"
elif command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  echo "==> Local python3.12 not on PATH; building with Docker container (--use-container)"
  BUILD_ARGS+=(--use-container)
else
  echo "ERROR: Neither python3.12 on PATH nor a running Docker daemon is available for sam build." >&2
  exit 1
fi

"${SAM_BIN}" build "${BUILD_ARGS[@]}"

echo "==> Deploying stack '${STACK_NAME}' to region '${REGION}'"
echo "    AllowedOrigins=${ALLOWED_ORIGINS}"
"${SAM_BIN}" deploy \
  --template-file "${BUILT_TEMPLATE}" \
  --region "${REGION}" \
  --stack-name "${STACK_NAME}" \
  --resolve-s3 \
  --capabilities CAPABILITY_IAM \
  --no-fail-on-empty-changeset \
  --parameter-overrides \
    "SolveReservedConcurrency=${SOLVE_RESERVED_CONCURRENCY}" \
    "AllowedOrigins=${ALLOWED_ORIGINS}" \
    "StageName=${STAGE_NAME}"

echo "==> Stack Outputs (${STACK_NAME} in ${REGION})"
aws cloudformation describe-stacks \
  --region "${REGION}" \
  --stack-name "${STACK_NAME}" \
  --query "Stacks[0].Outputs[].{Key:OutputKey,Value:OutputValue}" \
  --output table
