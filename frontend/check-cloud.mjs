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
for (const k of Object.keys(env)) {
  if (
    portfolio &&
    k.startsWith("VITE_") &&
    !["VITE_PORTFOLIO", "VITE_DEMO_MODE", "VITE_API_BASE_URL"].includes(k)
  )
    throw Error("Only the three public portfolio settings are allowed");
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
