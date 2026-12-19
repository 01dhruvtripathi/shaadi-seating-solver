/**
 * Verified AWS ap-south-1 (Mumbai) pricing constants recorded in WIN_LOG.md (2026-12-19).
 * Every figure returned here is explicitly labeled as an "estimate".
 */
export const AWS_PRICING_AP_SOUTH_1 = {
  region: "ap-south-1",
  lambdaRequestPer1M: 0.2,
  lambdaGbSec: 0.0000166667,
  sfnExpressRequestPer1M: 1.0,
  sfnExpressGbSec: 0.00001667,
  httpApiPer1M: 1.0,
  ddbWruPer1M: 0.71,
  ddbRruPer1M: 0.1425,
} as const;

export interface CostEstimateInput {
  solveSeeds?: number;
  solveMemoryMb?: number;
  solveDurationSec?: number;
  apiMemoryMb?: number;
  apiDurationSec?: number;
  sfnMemoryMb?: number;
  sfnDurationSec?: number;
  ddbWru?: number;
  ddbRru?: number;
}

export interface CostLineItem {
  service: string;
  usage: string;
  usd: number;
  formula: string;
}

export interface SolveCostEstimate {
  label: "estimate";
  region: string;
  items: CostLineItem[];
  totalPerSolveUsd: number;
  totalPer100SolvesUsd: number;
  formulaSummary: string;
}

export function estimateSolveCost(input: CostEstimateInput = {}): SolveCostEstimate {
  const solveSeeds = input.solveSeeds ?? 5;
  const solveMemoryGb = (input.solveMemoryMb ?? 1769) / 1024;
  const solveDurationSec = Math.max(0.2, input.solveDurationSec ?? 1.8);
  const apiMemoryGb = (input.apiMemoryMb ?? 512) / 1024;
  const apiDurationSec = Math.max(0.1, input.apiDurationSec ?? solveDurationSec + 0.35);
  const sfnMemoryGb = Math.max(64, input.sfnMemoryMb ?? 64) / 1024;
  const sfnDurationSec = Math.ceil(Math.max(0.1, input.sfnDurationSec ?? solveDurationSec + 0.2) * 10) / 10;
  const ddbWru = input.ddbWru ?? 4;
  const ddbRru = input.ddbRru ?? 4;

  const p = AWS_PRICING_AP_SOUTH_1;

  const httpApiUsd = p.httpApiPer1M / 1_000_000;
  const lambdaReqUsd = ((1 + solveSeeds) * p.lambdaRequestPer1M) / 1_000_000;
  const solveGbSec = solveSeeds * solveMemoryGb * solveDurationSec;
  const apiGbSec = apiMemoryGb * apiDurationSec;
  const lambdaDurUsd = (solveGbSec + apiGbSec) * p.lambdaGbSec;
  const sfnReqUsd = p.sfnExpressRequestPer1M / 1_000_000;
  const sfnGbSec = sfnMemoryGb * sfnDurationSec;
  const sfnDurUsd = sfnGbSec * p.sfnExpressGbSec;
  const ddbUsd = (ddbWru * p.ddbWruPer1M + ddbRru * p.ddbRruPer1M) / 1_000_000;

  const items: CostLineItem[] = [
    {
      service: "API Gateway (HTTP API)",
      usage: "1 request",
      usd: httpApiUsd,
      formula: `1 × $${p.httpApiPer1M.toFixed(2)}/1M`,
    },
    {
      service: "Lambda (API + 5× Solve)",
      usage: `${1 + solveSeeds} req, ${(solveGbSec + apiGbSec).toFixed(2)} GB-s`,
      usd: lambdaReqUsd + lambdaDurUsd,
      formula: `${1 + solveSeeds} × $${p.lambdaRequestPer1M.toFixed(2)}/1M + ${(solveGbSec + apiGbSec).toFixed(2)} GB-s × $${p.lambdaGbSec}`,
    },
    {
      service: "Step Functions Express",
      usage: `1 exec, ${sfnGbSec.toFixed(2)} GB-s`,
      usd: sfnReqUsd + sfnDurUsd,
      formula: `1 × $${p.sfnExpressRequestPer1M.toFixed(2)}/1M + ${sfnGbSec.toFixed(2)} GB-s × $${p.sfnExpressGbSec}`,
    },
    {
      service: "DynamoDB On-Demand",
      usage: `${ddbWru} WRU, ${ddbRru} RRU`,
      usd: ddbUsd,
      formula: `${ddbWru} × $${p.ddbWruPer1M.toFixed(2)}/1M + ${ddbRru} × $${p.ddbRruPer1M.toFixed(4)}/1M`,
    },
  ];

  const totalPerSolveUsd = items.reduce((acc, item) => acc + item.usd, 0);
  return {
    label: "estimate",
    region: p.region,
    items,
    totalPerSolveUsd,
    totalPer100SolvesUsd: totalPerSolveUsd * 100,
    formulaSummary: `estimate (ap-south-1): HTTP API + ${1 + solveSeeds} Lambda req (${(solveGbSec + apiGbSec).toFixed(2)} GB-s) + SFN Express (${sfnGbSec.toFixed(2)} GB-s) + DDB (${ddbWru}W/${ddbRru}R) = $${totalPerSolveUsd.toFixed(5)} / solve`,
  };
}
