const env = process.env;
if (env.VITE_DEMO_MODE !== "false")
  throw Error("Set VITE_DEMO_MODE=false for hosted builds");
for (const k of ["VITE_SUPABASE_URL", "VITE_API_BASE_URL"]) {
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
    k.startsWith("VITE_") &&
    /SECRET|SERVICE_ROLE|DATABASE_URL|GEMINI|N8N|PRIVATE/.test(k)
  )
    throw Error("Server settings must stay outside Vite");
}
const key = env.VITE_SUPABASE_ANON_KEY || "";
if (
  !key.startsWith("sb_publishable_") &&
  JSON.parse(Buffer.from(key.split(".")[1] || "e30", "base64url")).role !==
    "anon"
)
  throw Error("Use the public Supabase publishable or anon key");
