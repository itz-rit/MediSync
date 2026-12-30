import { test, expect } from "@playwright/test";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const guard = fileURLToPath(new URL("./check-cloud.mjs", import.meta.url));

for (const [name, api, accepted] of [
  ["hosted API", "https://api.invalid/api/v1", true],
  ["local staging API", "http://localhost:8000/api/v1", false],
  ["wrong API path", "https://api.invalid/", false],
]) {
  test(`production build guard checks ${name}`, () => {
    const result = spawnSync(process.execPath, [guard], {
      env: {
        VITE_DEMO_MODE: "false",
        VITE_API_BASE_URL: api,
        VITE_SUPABASE_URL: "https://project.invalid",
        VITE_SUPABASE_ANON_KEY: "sb_publishable_fixture",
      },
    });
    expect(result.status).toBe(accepted ? 0 : 1);
    if (!accepted) expect(result.stderr.toString()).toContain("Invalid VITE_API_BASE_URL");
  });
}

const vercelMetadata = {
  VITE_VERCEL_ENV: "production",
  VITE_VERCEL_TARGET_ENV: "production",
  VITE_VERCEL_URL: "demo.vercel.app",
  VITE_VERCEL_BRANCH_URL: "demo-main.vercel.app",
  VITE_VERCEL_PROJECT_PRODUCTION_URL: "demo.vercel.app",
  VITE_VERCEL_HASH_SALT: "fixture",
  VITE_VERCEL_GIT_PROVIDER: "github",
  VITE_VERCEL_GIT_REPO_SLUG: "MediSync",
  VITE_VERCEL_GIT_REPO_OWNER: "sample",
  VITE_VERCEL_GIT_REPO_ID: "123",
  VITE_VERCEL_GIT_COMMIT_REF: "main",
  VITE_VERCEL_GIT_COMMIT_SHA: "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  VITE_VERCEL_GIT_COMMIT_MESSAGE: "Test build",
  VITE_VERCEL_GIT_COMMIT_AUTHOR_LOGIN: "sample",
  VITE_VERCEL_GIT_COMMIT_AUTHOR_NAME: "Sample",
  VITE_VERCEL_GIT_PULL_REQUEST_ID: "",
};

const observability = {
  VITE_VERCEL_OBSERVABILITY_CLIENT_CONFIG: JSON.stringify({
    speedInsights: { scriptSrc: "/demo/script.js", endpoint: "/demo/vitals" },
  }),
};

for (const [name, overrides, expected] of [
  ["portfolio without cloud auth", {}, 0],
  ["Vercel framework metadata", vercelMetadata, 0],
  ["VITE_VERCEL_OBSERVABILITY_CLIENT_CONFIG", observability, 0],
  ["Vercel metadata with client config", { ...vercelMetadata, ...observability }, 0],
  ["unknown observability option", { VITE_VERCEL_OBSERVABILITY_CUSTOM: "fixture" }, 1],
  ["client config with secret", { ...observability, VITE_API_SECRET: "fixture" }, 1],
  ["unexpected app setting", { VITE_DEBUG: "true" }, 1],
  ["unlisted Vercel name", { VITE_VERCEL_CUSTOM: "fixture" }, 1],
  ["Vercel-prefixed token", { VITE_VERCEL_TOKEN: "fixture" }, 1],
  ["database credentials", { VITE_DATABASE_URL: "fixture" }, 1],
  ["privileged key", { VITE_SUPABASE_SERVICE_ROLE_KEY: "fixture" }, 1],
  ["API secret", { VITE_API_SECRET: "fixture" }, 1],
  ["mixed mode", { VITE_DEMO_MODE: "false" }, 1],
  ["private variables", { VITE_GEMINI_API_KEY: "fixture" }, 1],
  ["non-HTTPS demo", { VITE_API_BASE_URL: "http://example.invalid/api/v1" }, 1],
]) {
  test(name, () => {
    const result = spawnSync(process.execPath, [guard], {
      env: {
        VITE_PORTFOLIO: "true",
        VITE_DEMO_MODE: "true",
        VITE_API_BASE_URL: "https://example.invalid/api/v1",
        ...overrides,
      },
    });
    expect(result.status).toBe(expected);
  });
}
