import { mkdtemp, readdir, readFile, rm } from "node:fs/promises";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { dirname } from "node:path";
import { generate } from "openapi-typescript-codegen";

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const expected = resolve(packageRoot, "src/generated");
const input = resolve(packageRoot, "../../services/api/openapi.json");
const temporary = await mkdtemp(join(tmpdir(), "openapi-client-check-"));

async function files(root, relative = "") {
  const entries = await readdir(resolve(root, relative), { withFileTypes: true });
  const found = [];
  for (const entry of entries) {
    const child = join(relative, entry.name);
    if (entry.isDirectory()) {
      found.push(...(await files(root, child)));
    } else {
      found.push(child.replaceAll("\\", "/"));
    }
  }
  return found.sort();
}

try {
  await generate({
    input,
    output: temporary,
    httpClient: "fetch",
    clientName: "EarnPilotApiClient",
    useOptions: true,
  });
  const expectedFiles = await files(expected);
  const actualFiles = await files(temporary);
  if (JSON.stringify(expectedFiles) !== JSON.stringify(actualFiles)) {
    throw new Error("Generated client file list drift detected; run pnpm generate");
  }
  for (const relative of expectedFiles) {
    const left = await readFile(resolve(expected, relative));
    const right = await readFile(resolve(temporary, relative));
    if (!left.equals(right)) {
      throw new Error(`Generated client drift detected in ${relative}`);
    }
  }
  process.stdout.write("PASS: generated OpenAPI client is deterministic and current\n");
} finally {
  await rm(temporary, { recursive: true, force: true });
}
