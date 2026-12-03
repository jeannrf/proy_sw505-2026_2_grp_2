import { useCallback, useEffect, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { mensajeError } from "../api";

export function Card({ titulo, acciones, children, className = "" }: {
  titulo?: ReactNode; acciones?: ReactNode; children: ReactNode; className?: string;
}) {
  return (
    <section className={`rounded-xl border border-slate-200 bg-white shadow-sm ${className}`}>
      {(titulo || acciones) && (
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-5 py-3">
          <h2 className="font-semibold text-slate-800">{titulo}</h2>
          {acciones}
        </header>
      )}
      <div className="p-5">{children}</div>
    </section>
  );
}

type Variante = "primario" | "secundario" | "peligro" | "exito";
const VARIANTES: Record<Variante, string> = {
  primario: "bg-blue-800 text-white hover:bg-blue-900",
  secundario: "bg-white text-slate-700 border border-slate-300 hover:bg-slate-50",
  peligro: "bg-red-700 text-white hover:bg-red-800",
  exito: "bg-emerald-700 text-white hover:bg-emerald-800",
};

export function Boton({ variante = "primario", cargando, children, className = "", ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variante?: Variante; cargando?: boolean }) {
  return (
    <button
      {...props}
      disabled={props.disabled || cargando}
      className={`inline-flex items-center justify-center gap-2 rounded-lg px-4 py-2 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-50 ${VARIANTES[variante]} ${className}`}
    >
      {cargando && <span className="h-4 w-4 animate-spin rounded-full border-2 border-current border-t-transparent" />}
      {children}
    </button>
  );
}

export function Campo({ etiqueta, error, ayuda, children }: {
  etiqueta: string; error?: string; ayuda?: string; children: ReactNode;
}) {
  return (
    <label className="block text-sm">
      <span className="mb-1 block font-medium text-slate-700">{etiqueta}</span>
      {children}
      {ayuda && !error && <span className="mt-1 block text-xs text-slate-500">{ayuda}</span>}
      {error && <span className="mt-1 block text-xs text-red-600">{error}</span>}
    </label>
  );
}

export const inputCls =
  "w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-blue-700 focus:ring-2 focus:ring-blue-100";

export function Alerta({ tipo = "error", children }: { tipo?: "error" | "exito" | "info" | "aviso"; children: ReactNode }) {
  if (!children) return null;
  const estilos = {
    error: "border-red-200 bg-red-50 text-red-800",
    exito: "border-emerald-200 bg-emerald-50 text-emerald-800",
    info: "border-blue-200 bg-blue-50 text-blue-800",
    aviso: "border-amber-200 bg-amber-50 text-amber-900",
  }[tipo];
  return <div className={`rounded-lg border px-4 py-3 text-sm ${estilos}`}>{children}</div>;
}

const COLOR_ESTADO: Record<string, string> = {
  BORRADOR: "bg-slate-100 text-slate-700",
  PRESENTADO: "bg-blue-100 text-blue-800",
  EN_EVALUACION: "bg-indigo-100 text-indigo-800",
  EN_INSPECCION: "bg-purple-100 text-purple-800",
  PENDIENTE_DECISION: "bg-cyan-100 text-cyan-800",
  OBSERVADO: "bg-amber-100 text-amber-900",
  SUBSANADO: "bg-yellow-100 text-yellow-900",
  LICENCIA_EMITIDA: "bg-emerald-100 text-emerald-800",
  DENEGADO: "bg-red-100 text-red-800",
  IMPROCEDENTE: "bg-red-100 text-red-800",
  ABANDONADO: "bg-stone-200 text-stone-700",
  VIGENTE: "bg-emerald-100 text-emerald-800",
  CONFORME: "bg-emerald-100 text-emerald-800",
  ADJUNTADO: "bg-blue-100 text-blue-800",
  PENDIENTE: "bg-slate-100 text-slate-700",
  ABIERTA: "bg-amber-100 text-amber-900",
  REITERADA: "bg-red-100 text-red-800",
  RESPONDIDA: "bg-blue-100 text-blue-800",
  LEVANTADA: "bg-emerald-100 text-emerald-800",
  BAJO: "bg-emerald-100 text-emerald-800",
  MEDIO: "bg-yellow-100 text-yellow-900",
  ALTO: "bg-orange-100 text-orange-800",
  MUY_ALTO: "bg-red-100 text-red-800",
  FAVORABLE: "bg-emerald-100 text-emerald-800",
  DESFAVORABLE: "bg-red-100 text-red-800",
  PROGRAMADA: "bg-purple-100 text-purple-800",
  REALIZADA: "bg-slate-100 text-slate-700",
};

export function Insignia({ valor, texto }: { valor?: string | null; texto?: string }) {
  if (!valor) return null;
  return (
    <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium ${COLOR_ESTADO[valor] ?? "bg-slate-100 text-slate-700"}`}>
      {texto ?? valor.replaceAll("_", " ")}
    </span>
  );
}

export function Cargando() {
  return (
    <div className="flex items-center justify-center py-12 text-slate-500">
      <span className="mr-2 h-5 w-5 animate-spin rounded-full border-2 border-blue-800 border-t-transparent" /> Cargando…
    </div>
  );
}

export function Vacio({ children }: { children: ReactNode }) {
  return <p className="py-8 text-center text-sm text-slate-500">{children}</p>;
}

export function Dato({ etiqueta, children }: { etiqueta: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-slate-500">{etiqueta}</dt>
      <dd className="mt-0.5 text-sm text-slate-800">{children ?? "—"}</dd>
    </div>
  );
}

export function fecha(v?: string | null, conHora = false): string {
  if (!v) return "—";
  const d = v.length === 10 ? new Date(`${v}T12:00:00`) : new Date(v);
  return d.toLocaleString("es-PE", conHora
    ? { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" }
    : { day: "2-digit", month: "2-digit", year: "numeric" });
}

export function soles(v: number | string | null | undefined): string {
  return `S/ ${Number(v ?? 0).toFixed(2)}`;
}

/** Carga datos de la API con estado de carga, error y recarga. */
export function useDatos<T>(cargar: () => Promise<T>, deps: unknown[] = []) {
  const [datos, setDatos] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(true);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const recargar = useCallback(() => {
    setCargando(true);
    cargar()
      .then((d) => { setDatos(d); setError(""); })
      .catch((e) => setError(mensajeError(e)))
      .finally(() => setCargando(false));
  }, deps);
  useEffect(() => { recargar(); }, [recargar]);
  return { datos, error, cargando, recargar };
}

export function Tabla({ columnas, children }: { columnas: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
          <tr>{columnas.map((c) => <th key={c} className="px-3 py-2 font-medium">{c}</th>)}</tr>
        </thead>
        <tbody className="divide-y divide-slate-100">{children}</tbody>
      </table>
    </div>
  );
}
