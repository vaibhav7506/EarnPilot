import { describe, expect, it } from "vitest";
import { parseArtifactEnvironment, parseWebEnvironment } from "../src/index";

describe("web environment", () => {
  it("parses a complete server environment", () => {
    const result = parseWebEnvironment({
      APP_ENV: "development",
      APP_VERSION: "test",
      API_BASE_URL: "http://localhost:8080",
      APP_BASE_URL: "http://localhost:3000",
      LOG_LEVEL: "INFO",
      GITHUB_APP_CLIENT_ID: "client-id",
      GITHUB_APP_CLIENT_SECRET: "client-secret",
      GITHUB_ADMIN_USER_ID: "12345",
      AUTH_SESSION_SECRET: "a".repeat(32),
      API_AUTH_SECRET: "b".repeat(32),
    });
    expect(result.API_BASE_URL).toBe("http://localhost:8080");
  });
});

describe("artifact environment boundary", () => {
  it("allows local filesystem only in development", () => {
    const result = parseArtifactEnvironment({
      APP_ENV: "development",
      ARTIFACT_STORAGE_PROVIDER: "filesystem",
      ARTIFACT_LOCAL_ROOT: ".local/artifacts",
    });
    expect(result.ARTIFACT_STORAGE_PROVIDER).toBe("filesystem");
  });

  it("rejects filesystem outside development", () => {
    expect(() =>
      parseArtifactEnvironment({
        APP_ENV: "production",
        ARTIFACT_STORAGE_PROVIDER: "filesystem",
        ARTIFACT_LOCAL_ROOT: ".local/artifacts",
      }),
    ).toThrow("forbidden outside development");
  });

  it("fails closed when production R2 configuration is incomplete", () => {
    expect(() =>
      parseArtifactEnvironment({
        APP_ENV: "production",
        ARTIFACT_STORAGE_PROVIDER: "r2",
      }),
    ).toThrow("required outside development");
  });
});
