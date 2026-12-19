#!/usr/bin/env bash
set -euo pipefail

# One-command local test runner for Shaadi Seating Solver (Test Matrix #1-#9 and #11-#14).
# Uses .venv-dev when present; keeps Lambda runtime pure stdlib.
# Optional flags:
#   --with-audit   Run pip-audit (requires network access)
#   --with-e2e     Run Playwright E2E + axe-core checks if configured

WITH_AUDIT=0
WITH_E2E=0
for arg in "$@"; do
  case "${arg}" in
    --with-audit) WITH_AUDIT=1 ;;
    --with-e2e) WITH_E2E=1 ;;
    *)
      echo "Unknown option: ${arg}" >&2
      echo "Usage: bash scripts/test_all.sh [--with-audit] [--with-e2e]" >&2
      exit 2
      ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${REPO_ROOT}"

pick_python() {
  if [[ -x "${REPO_ROOT}/.venv-dev/Scripts/python.exe" ]]; then
    echo "${REPO_ROOT}/.venv-dev/Scripts/python.exe"
  elif [[ -x "${REPO_ROOT}/.venv-dev/bin/python" ]]; then
    echo "${REPO_ROOT}/.venv-dev/bin/python"
  elif command -v python3.12 >/dev/null 2>&1; then
    echo "python3.12"
  elif command -v py >/dev/null 2>&1 && py -3.12 -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)" >/dev/null 2>&1; then
    echo "py -3.12"
  elif command -v python3 >/dev/null 2>&1; then
    echo "python3"
  else
    echo "python"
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
echo "==> Using Python: ${PYTHON_CMD}"

echo ""
echo "==> [1/7] Python unit/integration/contract/property/moto tests"
# shellcheck disable=SC2086
if ${PYTHON_CMD} -c "import pytest_cov" >/dev/null 2>&1; then
  # shellcheck disable=SC2086
  COVERAGE_CORE=sysmon ${PYTHON_CMD} -m pytest -v tests/ --cov=solver --cov=backend.lambdas --cov=lambdas --cov-report=term-missing
else
  # shellcheck disable=SC2086
  ${PYTHON_CMD} -m pytest -v tests/
fi

echo ""
echo "==> [2/7] Solver benchmark (if present)"
if [[ -f "${REPO_ROOT}/scripts/benchmark_solver.py" ]]; then
  # shellcheck disable=SC2086
  ${PYTHON_CMD} "${REPO_ROOT}/scripts/benchmark_solver.py"
else
  echo "    SKIP: scripts/benchmark_solver.py not found"
fi

echo ""
echo "==> [3/7] Backend staging check"
# shellcheck disable=SC2086
${PYTHON_CMD} "${REPO_ROOT}/scripts/stage_backend.py"

echo ""
echo "==> [4/7] SAM validate --lint & cfn-lint"
SAM_BIN="$(pick_sam)"
if [[ -n "${SAM_BIN}" ]]; then
  "${SAM_BIN}" validate --lint --template "${REPO_ROOT}/backend/template.yaml" --region ap-south-1
else
  echo "    SKIP: sam CLI not found"
fi

if ${PYTHON_CMD} -m cfnlint --version >/dev/null 2>&1; then
  # shellcheck disable=SC2086
  ${PYTHON_CMD} -m cfnlint "${REPO_ROOT}/backend/template.yaml"
elif [[ -x "${REPO_ROOT}/.venv-dev/Scripts/cfn-lint.exe" ]]; then
  "${REPO_ROOT}/.venv-dev/Scripts/cfn-lint.exe" "${REPO_ROOT}/backend/template.yaml"
elif command -v cfn-lint >/dev/null 2>&1; then
  cfn-lint "${REPO_ROOT}/backend/template.yaml"
else
  echo "    SKIP: cfn-lint not installed in ${PYTHON_CMD}"
fi

echo ""
echo "==> [5/7] Static security scan (bandit) & optional pip-audit"
# shellcheck disable=SC2086
if ${PYTHON_CMD} -m bandit --version >/dev/null 2>&1; then
  # shellcheck disable=SC2086
  ${PYTHON_CMD} -m bandit -ll -q -r "${REPO_ROOT}/backend/lambdas" "${REPO_ROOT}/solver"
  echo "    bandit (-ll): OK"
else
  echo "    SKIP: bandit not installed in ${PYTHON_CMD}"
fi

if [[ "${WITH_AUDIT}" -eq 1 ]]; then
  # shellcheck disable=SC2086
  if ${PYTHON_CMD} -m pip_audit --version >/dev/null 2>&1; then
    # shellcheck disable=SC2086
    ${PYTHON_CMD} -m pip_audit -r "${REPO_ROOT}/requirements-dev.txt"
  else
    echo "    SKIP: pip-audit not installed in ${PYTHON_CMD}"
  fi
else
  echo "    SKIP: pip-audit (pass --with-audit to enable online advisory check)"
fi

echo ""
echo "==> [6/7] Frontend typecheck, unit tests, production build & bundle budget"
pushd "${REPO_ROOT}/frontend" >/dev/null
npx tsc --noEmit
if node -e "const p=require('./package.json'); process.exit(p.scripts && p.scripts.test ? 0 : 1)" 2>/dev/null; then
  npm test -- --run
else
  echo "    SKIP: no frontend 'test' script configured"
fi
npm run build

# Bundle size budget check: raw JS <= 350 kB, gzip <= 110 kB
node "${REPO_ROOT}/frontend/scripts/check_bundle.mjs"

if [[ "${WITH_E2E}" -eq 1 ]]; then
  if ls playwright.config.* >/dev/null 2>&1; then
    echo ""
    echo "==> [7/7] Playwright E2E + axe-core checks"
    CI=1 npx playwright test --retries=0
  else
    echo ""
    echo "==> [7/7] SKIP: no playwright.config.* found"
  fi
else
  echo ""
  echo "==> [7/7] SKIP: Playwright E2E (pass --with-e2e to run)"
fi
popd >/dev/null

echo ""
echo "==> ALL LOCAL HARDENING CHECKS PASSED"
