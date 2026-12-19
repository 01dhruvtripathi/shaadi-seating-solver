import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { gzipSync } from "node:zlib";

const MAX_RAW_BYTES = 350 * 1024;
const MAX_GZIP_BYTES = 110 * 1024;

const distAssetsDir = resolve(import.meta.dirname, "..", "dist", "assets");

const jsFiles = readdirSync(distAssetsDir)
  .filter((name) => name.endsWith(".js"))
  .sort();

if (jsFiles.length === 0) {
  console.error(`ERROR: No .js bundles found in ${distAssetsDir}`);
  process.exit(1);
}

let totalRaw = 0;
let totalGzip = 0;
let failed = false;

console.log("Bundle budget check (max raw: 350.00 kB, max gzip: 110.00 kB):");
for (const file of jsFiles) {
  const fullPath = join(distAssetsDir, file);
  const content = readFileSync(fullPath);
  const rawBytes = statSync(fullPath).size;
  const gzipBytes = gzipSync(content, { level: 9 }).length;
  totalRaw += rawBytes;
  totalGzip += gzipBytes;

  const rawKb = (rawBytes / 1024).toFixed(2);
  const gzipKb = (gzipBytes / 1024).toFixed(2);
  console.log(`  ${file}: ${rawBytes} B (${rawKb} kB raw) | ${gzipBytes} B (${gzipKb} kB gzip)`);

  if (rawBytes > MAX_RAW_BYTES || gzipBytes > MAX_GZIP_BYTES) {
    failed = true;
  }
}

console.log(
  `  TOTAL: ${totalRaw} B (${(totalRaw / 1024).toFixed(2)} kB raw) | ${totalGzip} B (${(totalGzip / 1024).toFixed(2)} kB gzip)`,
);

if (totalRaw > MAX_RAW_BYTES) {
  console.error(
    `FAIL: Total JS raw size ${totalRaw} B (${(totalRaw / 1024).toFixed(2)} kB) exceeds ${MAX_RAW_BYTES} B (350 kB).`,
  );
  failed = true;
}

if (totalGzip > MAX_GZIP_BYTES) {
  console.error(
    `FAIL: Total JS gzip size ${totalGzip} B (${(totalGzip / 1024).toFixed(2)} kB) exceeds ${MAX_GZIP_BYTES} B (110 kB).`,
  );
  failed = true;
}

if (failed) {
  process.exit(1);
}

console.log("PASS: Bundle size is within budget.");
