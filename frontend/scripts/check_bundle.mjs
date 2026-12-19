import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { gzipSync } from "node:zlib";

const MAX_ENTRY_RAW_BYTES = 450 * 1024;
const MAX_ENTRY_GZIP_BYTES = 110 * 1024;
const MAX_LAZY_CHUNK_RAW_BYTES = 80 * 1024;
const MAX_OFFLINE_SAMPLE_RAW_BYTES = 160 * 1024;

const distAssetsDir = resolve(import.meta.dirname, "..", "dist", "assets");

const jsFiles = readdirSync(distAssetsDir)
  .filter((name) => name.endsWith(".js"))
  .sort();

if (jsFiles.length === 0) {
  console.error(`ERROR: No .js bundles found in ${distAssetsDir}`);
  process.exit(1);
}

const entryFiles = jsFiles.filter((name) => /^index-.*\.js$/.test(name));
if (entryFiles.length === 0) {
  console.error(`ERROR: No entry chunk (index-*.js) found in ${distAssetsDir}`);
  process.exit(1);
}

let entryRaw = 0;
let entryGzip = 0;
let totalRaw = 0;
let totalGzip = 0;
let failed = false;

console.log(
  "Bundle budget check (entry max: 450.00 kB raw / 110.00 kB gzip; lazy chunk max: 80.00 kB raw; offline_sample max: 160.00 kB raw):",
);

for (const file of jsFiles) {
  const fullPath = join(distAssetsDir, file);
  const content = readFileSync(fullPath);
  const rawBytes = statSync(fullPath).size;
  const gzipBytes = gzipSync(content, { level: 9 }).length;
  const isEntry = entryFiles.includes(file);
  const isOfflineSample = /^offline_sample-.*\.js$/i.test(file);

  totalRaw += rawBytes;
  totalGzip += gzipBytes;
  if (isEntry) {
    entryRaw += rawBytes;
    entryGzip += gzipBytes;
  }

  const tag = isEntry ? "[entry]" : isOfflineSample ? "[data ]" : "[lazy ]";
  console.log(
    `  ${tag} ${file}: ${rawBytes} B (${(rawBytes / 1024).toFixed(2)} kB raw) | ${gzipBytes} B (${(gzipBytes / 1024).toFixed(2)} kB gzip)`,
  );

  if (!isEntry) {
    const limit = isOfflineSample ? MAX_OFFLINE_SAMPLE_RAW_BYTES : MAX_LAZY_CHUNK_RAW_BYTES;
    const label = isOfflineSample ? "160 kB" : "80 kB";
    if (rawBytes > limit) {
      console.error(
        `FAIL: Lazy chunk ${file} raw size ${rawBytes} B (${(rawBytes / 1024).toFixed(2)} kB) exceeds ${limit} B (${label}).`,
      );
      failed = true;
    }
  }
}

console.log(
  `  ENTRY: ${entryRaw} B (${(entryRaw / 1024).toFixed(2)} kB raw) | ${entryGzip} B (${(entryGzip / 1024).toFixed(2)} kB gzip)`,
);
console.log(
  `  TOTAL (${jsFiles.length} chunks): ${totalRaw} B (${(totalRaw / 1024).toFixed(2)} kB raw) | ${totalGzip} B (${(totalGzip / 1024).toFixed(2)} kB gzip)`,
);

if (entryRaw > MAX_ENTRY_RAW_BYTES) {
  console.error(
    `FAIL: Entry JS raw size ${entryRaw} B (${(entryRaw / 1024).toFixed(2)} kB) exceeds ${MAX_ENTRY_RAW_BYTES} B (450 kB).`,
  );
  failed = true;
}

if (entryGzip > MAX_ENTRY_GZIP_BYTES) {
  console.error(
    `FAIL: Entry JS gzip size ${entryGzip} B (${(entryGzip / 1024).toFixed(2)} kB) exceeds ${MAX_ENTRY_GZIP_BYTES} B (110 kB).`,
  );
  failed = true;
}

if (failed) {
  process.exit(1);
}

console.log("PASS: Entry and lazy bundle sizes are within budget.");
