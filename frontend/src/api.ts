// Cliente HTTP de la API REST (/api/v1). Agrega el JWT, renueva la sesión y normaliza errores.

const BASE = "/api/v1";
const CLAVE_SESION = "simulif.sesion";

export interface Usuario {
  id_usuario: number;
  correo: string;
  nombres: string;
  roles: string[];
  id_solicitante: number | null;
}

export interface Sesion {
  access_token: string;
  refresh_token: string;
  usuario: Usuario;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public codigo: string,
    mensaje: string,
    public detalle: Record<string, unknown> = {},
  ) {
    super(mensaje);
  }
}

export function leerSesion(): Sesion | null {
  try {
    const raw = localStorage.getItem(CLAVE_SESION);
    return raw ? (JSON.parse(raw) as Sesion) : null;
  } catch {
    return null;
  }
}

export function guardarSesion(s: Sesion | null) {
  try {
    if (s) localStorage.setItem(CLAVE_SESION, JSON.stringify(s));
    else localStorage.removeItem(CLAVE_SESION);
  } catch {
    /* almacenamiento no disponible */
  }
  window.dispatchEvent(new Event("simulif:sesion"));
}

async function refrescar(): Promise<boolean> {
  const s = leerSesion();
  if (!s) return false;
  const r = await fetch(`${BASE}/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: s.refresh_token }),
  });
  if (!r.ok) {
    guardarSesion(null);
    return false;
  }
  guardarSesion((await r.json()) as Sesion);
  return true;
}

async function aError(r: Response): Promise<ApiError> {
  try {
    const cuerpo = await r.json();
    const e = cuerpo.error ?? {};
    return new ApiError(r.status, e.codigo ?? "ERROR", e.mensaje ?? r.statusText, e.detalle ?? {});
  } catch {
    return new ApiError(r.status, "ERROR", `Error ${r.status}`);
  }
}

async function peticion(ruta: string, init: RequestInit = {}, reintento = true): Promise<Response> {
  const s = leerSesion();
  const headers = new Headers(init.headers);
  if (s) headers.set("Authorization", `Bearer ${s.access_token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const r = await fetch(`${BASE}${ruta}`, { ...init, headers });
  if (r.status === 401 && s && reintento && !ruta.startsWith("/auth/")) {
    if (await refrescar()) return peticion(ruta, init, false);
  }
  if (!r.ok) throw await aError(r);
  return r;
}

export const api = {
  async get<T>(ruta: string): Promise<T> {
    return (await peticion(ruta)).json();
  },
  async post<T>(ruta: string, cuerpo?: unknown): Promise<T> {
    const r = await peticion(ruta, { method: "POST", body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo) });
    return r.status === 204 ? (undefined as T) : r.json();
  },
  async put<T>(ruta: string, cuerpo: unknown): Promise<T> {
    return (await peticion(ruta, { method: "PUT", body: JSON.stringify(cuerpo) })).json();
  },
  async patch<T>(ruta: string, cuerpo: unknown): Promise<T> {
    return (await peticion(ruta, { method: "PATCH", body: JSON.stringify(cuerpo) })).json();
  },
  async del(ruta: string): Promise<void> {
    await peticion(ruta, { method: "DELETE" });
  },
  async subir<T>(ruta: string, datos: FormData): Promise<T> {
    return (await peticion(ruta, { method: "POST", body: datos })).json();
  },
  /** Descarga un documento protegido y lo abre en una pestaña nueva. */
  async abrirDocumento(id: number) {
    const r = await peticion(`/documentos/${id}/descarga`);
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement("a");
    a.href = url;
    a.target = "_blank";
    a.rel = "noopener";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
  },
};

export function mensajeError(e: unknown): string {
  if (e instanceof ApiError) {
    const faltantes = e.detalle?.faltantes;
    if (Array.isArray(faltantes) && faltantes.length && typeof faltantes[0] === "string" && faltantes[0].length > 24)
      return `${e.message}: ${faltantes.join("; ")}`;
    return e.message;
  }
  return e instanceof Error ? e.message : "Error inesperado";
}
