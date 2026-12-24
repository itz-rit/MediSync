import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const api = process.argv[2] === "api";
const origin = api ? "http://127.0.0.1:8000" : "http://localhost:5173";
const label = api ? "API" : "frontend";
const options = { signal: AbortSignal.timeout(4000), redirect: "error" };

async function running() {
  const response = await fetch(origin + (api ? "/openapi.json" : "/"), options);
  if (!response.ok) return false;
  if (!api) {
    const html = await response.text();
    return html.includes("<title>MediSync") && html.includes("/@vite/client");
  }
  const { paths } = await response.json();
  if (!paths?.["/api/v1/appointments"] || !paths["/api/v1/ml/bed-occupancy"]) return false;
  const health = await fetch(origin + "/api/v1/health", options);
  return health.ok && (await health.json()).status === "ok";
}

if (await running().catch(() => false)) {
  console.log(`MediSync ${label} is already running at ${origin}${api ? "/docs" : ""}`);
} else {
  const cwd = fileURLToPath(new URL(api ? "./backend/" : "./frontend/", import.meta.url));
  const result = api
    ? spawnSync(fileURLToPath(new URL("./backend/.venv/Scripts/python.exe", import.meta.url)), ["-m", "uvicorn", "app.main:app"], { cwd, stdio: "inherit" })
    : spawnSync(process.execPath, [process.env.npm_execpath, "run", "dev", "--", "--strictPort"], { cwd, stdio: "inherit" });
  if (result.error) console.error(result.error.message);
  process.exitCode = result.status ?? 1;
}
