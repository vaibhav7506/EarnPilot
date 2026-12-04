import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { gzipSync } from "node:zlib";

const webRoot = resolve("apps/web");
const nextRoot = join(webRoot, ".next");
const manifest = JSON.parse(readFileSync(join(nextRoot, "app-build-manifest.json"), "utf8"));
const limits = {
  routeBytes: 160 * 1024,
  individualJavaScriptBytes: 90 * 1024,
  individualCssBytes: 45 * 1024,
  individualRawBytes: 250 * 1024,
};

const failures = [];
let largestRoute = { name: "", bytes: 0 };
const seen = new Set();

for (const [route, files] of Object.entries(manifest.pages)) {
  const uniqueFiles = [...new Set(files)];
  const bytes = uniqueFiles.reduce((total, file) => {
    const absolute = join(nextRoot, file);
    const size = gzipSync(readFileSync(absolute), { level: 9 }).length;
    seen.add(file);
    return total + size;
  }, 0);
  if (bytes > largestRoute.bytes) largestRoute = { name: route, bytes };
  if (bytes > limits.routeBytes) {
    failures.push(`${route}: ${(bytes / 1024).toFixed(1)} KiB exceeds 160 KiB route budget`);
  }
}

for (const file of seen) {
  const content = readFileSync(join(nextRoot, file));
  const size = gzipSync(content, { level: 9 }).length;
  if (content.length > limits.individualRawBytes) {
    failures.push(
      `${file}: ${(content.length / 1024).toFixed(1)} KiB exceeds 250 KiB raw asset budget`,
    );
  }
  if (file.endsWith(".js") && size > limits.individualJavaScriptBytes) {
    failures.push(`${file}: ${(size / 1024).toFixed(1)} KiB exceeds 90 KiB JS budget`);
  }
  if (file.endsWith(".css") && size > limits.individualCssBytes) {
    failures.push(`${file}: ${(size / 1024).toFixed(1)} KiB exceeds 45 KiB CSS budget`);
  }
}

if (failures.length) {
  console.error(failures.join("\n"));
  process.exit(1);
}

console.log(
  `PASS web budgets: largest route ${largestRoute.name} ${(largestRoute.bytes / 1024).toFixed(1)} KiB; ` +
    `${seen.size} unique assets checked (gzip transfer sizes)`,
);
