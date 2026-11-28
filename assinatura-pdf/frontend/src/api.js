// O access token vive só em memória (nunca em localStorage). O refresh token fica num
// cookie HttpOnly que o navegador envia sozinho ao /auth/refresh.
const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";

let accessToken = null;
const listeners = new Set();

export const session = {
  set(token) { accessToken = token; listeners.forEach((f) => f(!!token)); },
  subscribe(f) { listeners.add(f); return () => listeners.delete(f); },
};

export class ApiError extends Error {
  constructor(body, status) {
    super(body?.message || "Erro inesperado. Tente novamente.");
    this.code = body?.code;
    this.fields = body?.fields || [];
    this.status = status;
  }
}

function send(path, { method = "GET", json, form, auth = true } = {}) {
  const headers = {};
  if (json !== undefined) headers["Content-Type"] = "application/json";
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`;
  return fetch(BASE + path, {
    method, headers, credentials: "include",
    body: json !== undefined ? JSON.stringify(json) : form,
  });
}

let refreshing = null;
export function refresh() {
  refreshing ??= send("/auth/refresh", { method: "POST", auth: false })
    .then(async (r) => {
      if (!r.ok) throw new ApiError(await r.json().catch(() => ({})), r.status);
      const body = await r.json();
      session.set(body.access_token);
    })
    .finally(() => { refreshing = null; });
  return refreshing;
}

// Devolve JSON, ou a Response crua quando o corpo não é JSON (o PDF assinado).
export async function api(path, opts = {}) {
  let r = await send(path, opts);
  if (r.status === 401 && opts.auth !== false) {
    try { await refresh(); r = await send(path, opts); } catch { session.set(null); }
  }
  if (!r.ok) throw new ApiError(await r.json().catch(() => ({})), r.status);
  return (r.headers.get("content-type") || "").includes("application/json") ? r.json() : r;
}

export function errorText(e) {
  if (e instanceof ApiError && e.fields.length) return e.fields.map((f) => `${f.field}: ${f.reason}`).join(" · ");
  return e.message || "Erro inesperado.";
}
