// Relais très fin : toute la logique du jeu est dans PostgreSQL (schéma privé « lx », fonction public.lx_api).
// Aucune clé secrète dans le code : SUPABASE_URL et SUPABASE_SERVICE_ROLE_KEY sont fournies automatiquement par Supabase.
const URL_BASE = Deno.env.get("SUPABASE_URL")!;
const SERVICE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const CORS = {
  "access-control-allow-origin": "*",
  "access-control-allow-headers": "authorization, content-type, x-admin-pin, x-expert-pin, apikey, x-client-info",
  "access-control-allow-methods": "GET, POST, PUT, OPTIONS",
  "access-control-max-age": "86400",
};
const JSON_HEADERS = { ...CORS, "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff" };
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });
  let path = new URL(req.url).pathname.replace(/^\/functions\/v1/, "");
  if (!path.startsWith("/api")) path = "/api" + path;
  if (path === "/api/healthz" || path === "/api") return reply(200, { ok: true });
  let body: unknown = {};
  if (req.method === "POST" || req.method === "PUT") {
    const raw = await req.text();
    if (raw.length > 100_000) return reply(413, { error: "trop_volumineux" });
    try { body = raw ? JSON.parse(raw) : {}; } catch { return reply(400, { error: "json" }); }
  }
  const ip = req.headers.get("cf-connecting-ip") || (req.headers.get("x-forwarded-for") || "").split(",")[0].trim() || "inconnu";
  const headers: Record<string, string> = { "x-lx-ip": ip };
  for (const k of ["authorization", "x-admin-pin", "x-expert-pin"]) { const v = req.headers.get(k); if (v) headers[k] = v; }
  try {
    const r = await fetch(`${URL_BASE}/rest/v1/rpc/lx_api`, {
      method: "POST",
      headers: { apikey: SERVICE_KEY, authorization: `Bearer ${SERVICE_KEY}`, "content-type": "application/json" },
      body: JSON.stringify({ p_method: req.method, p_path: path, p_body: body, p_headers: headers }),
    });
    if (!r.ok) return reply(502, { error: "serveur" });
    const out = await r.json();
    return reply(out.status, out.body);
  } catch { return reply(502, { error: "serveur" }); }
});
