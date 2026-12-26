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
