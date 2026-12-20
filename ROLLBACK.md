# Rollback Kit — Shaadi Seating Solver (`v5-live-perf` Snapshot)

Snapshot captured **`2026-12-20 10:46 +05:30`** before any Phase 3 fixes. **Do NOT execute unless a deploy breaks the live system.**

## Recorded Identifiers & Exact Parameters
- **Region:** `ap-south-1`
- **Stack:** `shaadi-seating-solver` (`CREATE_COMPLETE`)
- **Parameters (MUST reuse identically on any redeploy):**
  - `AllowedOrigins=http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173,https://main.d2q3i7xzaymsbe.amplifyapp.com`
  - `StageName=$default`
  - `EnableWarmer=true`
  - `SolveReservedConcurrency=0`
- **Amplify App ID:** `d2q3i7xzaymsbe` · **Branch:** `main` · **Active Job ID:** `0000000002` (`SUCCEED`)
- **Live URL:** `https://main.d2q3i7xzaymsbe.amplifyapp.com`
- **API URL:** `https://m6olxubk19.execute-api.ap-south-1.amazonaws.com`
- **State Machine ARN:** `arn:aws:states:ap-south-1:****3818:stateMachine:SeatingStateMachine-JuGQzEo8Ldy6`
- **Git Baseline:** `master` / `origin/master` = `17bb4a7bfa3e5c15f0ead5735ea898516524e237` (tag `v5-live-perf`)
- **Lambda `CodeSha256` (all 6 functions, `108,901 B`):** `KBWkyvmG4TOKMF1LtaWAApEdLVXmtPcIRhrgMjzvkPE=`
- **Frontend Rollback Zip:** `rollback/frontend-live.zip` (`187,130 B`, `21` files, `sha256=9bf75c5b2fe14117ce6cab05cfa142a6969efbd0ff3402a46f06e50bd683e04f`)

## 1. Restore Backend (`shaadi-seating-solver`)

```powershell
git checkout v5-live-perf
.\.venv-dev\Scripts\python.exe scripts/stage_backend.py
& "C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd" build -t backend/template.yaml --build-dir backend/.aws-sam/build
& "C:\Program Files\Amazon\AWSSAMCLI\bin\sam.cmd" deploy `
  --template-file backend/.aws-sam/build/template.yaml `
  --stack-name shaadi-seating-solver `
  --region ap-south-1 `
  --capabilities CAPABILITY_IAM `
  --resolve-s3 `
  --no-confirm-changeset `
  --no-fail-on-empty-changeset `
  --parameter-overrides `
    "AllowedOrigins=http://localhost:4173,http://127.0.0.1:4173,http://localhost:5173,https://main.d2q3i7xzaymsbe.amplifyapp.com" `
    'StageName=$default' `
    "EnableWarmer=true" `
    "SolveReservedConcurrency=0"
```

Verify: `aws cloudformation describe-stacks --stack-name shaadi-seating-solver --region ap-south-1 --query "Stacks[0].StackStatus"` returns `UPDATE_COMPLETE` (or `CREATE_COMPLETE`).

## 2. Restore Frontend (Amplify `d2q3i7xzaymsbe` / `main`)

```powershell
$dep = aws amplify create-deployment --app-id d2q3i7xzaymsbe --branch-name main --region ap-south-1 --output json | ConvertFrom-Json
Invoke-WebRequest -Method Put -Uri $dep.zipUploadUrl -InFile "rollback\frontend-live.zip" -ContentType "application/zip"
aws amplify start-deployment --app-id d2q3i7xzaymsbe --branch-name main --job-id $dep.jobId --region ap-south-1
aws amplify get-job --app-id d2q3i7xzaymsbe --branch-name main --job-id $dep.jobId --region ap-south-1 --query "job.summary.status"
```

Verify: returns `"SUCCEED"`, and `https://main.d2q3i7xzaymsbe.amplifyapp.com` serves `assets/index-HaB1PEL0.js` (`354,441 B`).
