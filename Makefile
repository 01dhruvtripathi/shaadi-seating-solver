.PHONY: test-all test-live stage sam-validate deploy bench

REGION ?= ap-south-1
STACK_NAME ?= shaadi-seating-solver

PYTHON := $(shell if [ -x .venv-dev/Scripts/python.exe ]; then echo .venv-dev/Scripts/python.exe; elif [ -x .venv-dev/bin/python ]; then echo .venv-dev/bin/python; elif command -v python3.12 >/dev/null 2>&1; then echo python3.12; elif command -v python3 >/dev/null 2>&1; then echo python3; else echo python; fi)
SAM := $(shell if command -v sam >/dev/null 2>&1; then echo sam; elif [ -f "/c/Program Files/Amazon/AWSSAMCLI/bin/sam.cmd" ]; then echo "/c/Program Files/Amazon/AWSSAMCLI/bin/sam.cmd"; else echo sam; fi)

test-all:
	bash scripts/test_all.sh

test-live:
	@test -n "$(API_URL)" || (echo "ERROR: set API_URL=https://..." && exit 2)
	@test -n "$(ORIGIN)" || (echo "ERROR: set ORIGIN=https://..." && exit 2)
	$(PYTHON) scripts/test_live.py --api-url "$(API_URL)" --origin "$(ORIGIN)" $(if $(SFN_ARN),--sfn-arn "$(SFN_ARN)",) --region "$(REGION)"

stage:
	$(PYTHON) scripts/stage_backend.py

sam-validate:
	"$(SAM)" validate --lint --template backend/template.yaml --region "$(REGION)"

bench:
	$(PYTHON) scripts/benchmark_solver.py

deploy:
	bash scripts/deploy.sh
