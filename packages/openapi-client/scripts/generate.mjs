import { mkdir, rm } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { generate } from "openapi-typescript-codegen";

const packageRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const output = resolve(packageRoot, "src/generated");
const input = resolve(packageRoot, "../../services/api/openapi.json");

await rm(output, { recursive: true, force: true });
await mkdir(output, { recursive: true });
await generate({
  input,
  output,
  httpClient: "fetch",
  clientName: "EarnPilotApiClient",
  useOptions: true,
});
process.stdout.write("Generated deterministic OpenAPI client\n");
