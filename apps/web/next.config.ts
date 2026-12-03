import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  experimental: {
    cpus: 1,
    staticGenerationMaxConcurrency: 1,
    staticGenerationMinPagesPerWorker: 25,
  },
  poweredByHeader: false,
  reactStrictMode: true,
  transpilePackages: ["@earnpilot/config", "@earnpilot/openapi-client"],
};

export default async function config() {
  if (process.env.NODE_ENV === "development") {
    const { initOpenNextCloudflareForDev } = await import("@opennextjs/cloudflare");
    initOpenNextCloudflareForDev();
  }

  return nextConfig;
}
