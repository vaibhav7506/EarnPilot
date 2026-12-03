import "server-only";
import { parseWebEnvironment } from "@earnpilot/config";

export function getWebEnvironment() {
  return parseWebEnvironment(process.env);
}
