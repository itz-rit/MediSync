export const portfolio = import.meta.env.VITE_PORTFOLIO === "true";
export const local = import.meta.env.VITE_DEMO_MODE !== "false";
async function client() {
  const { createClient } = await import("@supabase/supabase-js");
  return createClient(
    import.meta.env.VITE_SUPABASE_URL,
    import.meta.env.VITE_SUPABASE_ANON_KEY,
    {
      auth: {
        persistSession: false,
        autoRefreshToken: false,
        detectSessionInUrl: false,
      },
    },
  );
}
export async function signIn(values: object) {
  const login = values as { login: string; password: string };
  const { data, error } = await (
    await client()
  ).auth.signInWithPassword({ email: login.login, password: login.password });
  if (error || !data.session) throw Error("Unable to sign in");
  return { token: data.session.access_token };
}
export async function signOut() {
  const base = import.meta.env.VITE_SUPABASE_URL;
  await fetch(base + "/auth/v1/logout?scope=local", {
    method: "POST",
    headers: {
      Authorization: "Bearer " + sessionStorage.token,
      apikey: import.meta.env.VITE_SUPABASE_ANON_KEY,
    },
  });
}
