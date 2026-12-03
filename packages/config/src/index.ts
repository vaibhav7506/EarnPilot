import { z } from "zod";

export const runtimeEnvironmentSchema = z.enum(["development", "test", "staging", "production"]);

const webEnvironmentSchema = z.object({
  APP_ENV: runtimeEnvironmentSchema,
  APP_VERSION: z.string().min(1),
  API_BASE_URL: z.string().url(),
  LOG_LEVEL: z.enum(["DEBUG", "INFO", "WARNING", "ERROR"]).default("INFO"),
  APP_BASE_URL: z.string().url(),
  GITHUB_APP_CLIENT_ID: z.string().min(1),
  GITHUB_APP_CLIENT_SECRET: z.string().min(1),
  GITHUB_ADMIN_USER_ID: z.string().regex(/^\d+$/),
  AUTH_SESSION_SECRET: z.string().min(32),
  API_AUTH_SECRET: z.string().min(32),
});

export type WebEnvironment = z.infer<typeof webEnvironmentSchema>;

export function parseWebEnvironment(
  environment: Record<string, string | undefined>,
): WebEnvironment {
  return webEnvironmentSchema.parse(environment);
}

const artifactEnvironmentSchema = z.object({
  APP_ENV: runtimeEnvironmentSchema,
  ARTIFACT_STORAGE_PROVIDER: z.enum(["filesystem", "r2"]),
  ARTIFACT_LOCAL_ROOT: z.string().min(1).optional(),
  R2_ACCOUNT_ID: z.string().min(1).optional(),
  R2_BUCKET: z.string().min(1).optional(),
  R2_ACCESS_KEY_ID: z.string().min(1).optional(),
  R2_SECRET_ACCESS_KEY: z.string().min(1).optional(),
});

export type ArtifactEnvironment = z.infer<typeof artifactEnvironmentSchema>;

export function parseArtifactEnvironment(
  environment: Record<string, string | undefined>,
): ArtifactEnvironment {
  const parsed = artifactEnvironmentSchema.parse(environment);
  if (parsed.APP_ENV === "development") {
    if (parsed.ARTIFACT_STORAGE_PROVIDER !== "filesystem" || !parsed.ARTIFACT_LOCAL_ROOT) {
      throw new Error("Development artifact storage requires a local filesystem root");
    }
    return parsed;
  }
  if (parsed.ARTIFACT_STORAGE_PROVIDER !== "r2") {
    throw new Error("Filesystem artifact storage is forbidden outside development");
  }
  const required = [
    parsed.R2_ACCOUNT_ID,
    parsed.R2_BUCKET,
    parsed.R2_ACCESS_KEY_ID,
    parsed.R2_SECRET_ACCESS_KEY,
  ];
  if (required.some((value) => !value)) {
    throw new Error("R2 configuration is required outside development");
  }
  return parsed;
}
