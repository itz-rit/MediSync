const env = process.env;
const portfolio = env.VITE_PORTFOLIO === "true";
if (env.VITE_DEMO_MODE !== (portfolio ? "true" : "false"))
  throw Error("Demo mode must match the selected deployment");
for (const k of portfolio
  ? ["VITE_API_BASE_URL"]
  : ["VITE_SUPABASE_URL", "VITE_API_BASE_URL"]) {
  const url = new URL(env[k]);
  if (
    url.protocol !== "https:" ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname !== (k === "VITE_API_BASE_URL" ? "/api/v1" : "/")
  )
    throw Error("Invalid " + k);
}
// https://vercel.com/docs/environment-variables/framework-environment-variables
// Keep this list exact so a custom VITE_VERCEL_* name cannot bypass the guard.
const vercelMetadata = new Set([
  "VITE_VERCEL_ENV",
  "VITE_VERCEL_TARGET_ENV",
  "VITE_VERCEL_URL",
  "VITE_VERCEL_BRANCH_URL",
  "VITE_VERCEL_PROJECT_PRODUCTION_URL",
  "VITE_VERCEL_HASH_SALT",
  "VITE_VERCEL_GIT_PROVIDER",
  "VITE_VERCEL_GIT_REPO_SLUG",
  "VITE_VERCEL_GIT_REPO_OWNER",
  "VITE_VERCEL_GIT_REPO_ID",
  "VITE_VERCEL_GIT_COMMIT_REF",
  "VITE_VERCEL_GIT_COMMIT_SHA",
  "VITE_VERCEL_GIT_COMMIT_MESSAGE",
  "VITE_VERCEL_GIT_COMMIT_AUTHOR_LOGIN",
  "VITE_VERCEL_GIT_COMMIT_AUTHOR_NAME",
  "VITE_VERCEL_GIT_PULL_REQUEST_ID",
  // Public build-time client options documented separately from framework metadata.
  // https://vercel.com/docs/speed-insights/package#dynamic-configuration
  "VITE_VERCEL_OBSERVABILITY_CLIENT_CONFIG",
]);
for (const k of Object.keys(env)) {
  if (
    portfolio &&
    k.startsWith("VITE_") &&
    !vercelMetadata.has(k) &&
    !["VITE_PORTFOLIO", "VITE_DEMO_MODE", "VITE_API_BASE_URL"].includes(k)
  )
    throw Error("Unexpected portfolio environment variable: " + k);
  if (
    k.startsWith("VITE_") &&
    /SECRET|SERVICE_ROLE|DATABASE_URL|GEMINI|N8N|PRIVATE/.test(k)
  )
    throw Error("Server settings must stay outside Vite");
}
if (portfolio) process.exit(0);
const key = env.VITE_SUPABASE_ANON_KEY || "";
if (
  !key.startsWith("sb_publishable_") &&
  JSON.parse(Buffer.from(key.split(".")[1] || "e30", "base64url")).role !==
    "anon"
)
  throw Error("Use the public Supabase publishable or anon key");
