interface CloudflareEnv {
  APP_ENV: "development" | "test" | "staging" | "production";
  APP_VERSION: string;
  API_BASE_URL: string;
  LOG_LEVEL: "DEBUG" | "INFO" | "WARNING" | "ERROR";
}
