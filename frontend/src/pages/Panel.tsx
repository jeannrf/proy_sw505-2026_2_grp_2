import { useState } from "react";
import { api } from "../api";
import { Alerta, Card, Cargando, Tabla, fecha, inputCls, useDatos } from "../components/ui";

interface Indicadores {
  por_estado: Record<string, number>;
  licencias_por_riesgo: Record<string, number>;
  licencias_por_mes: { mes: string; total: number }[];
  por_vencer: number;
  silencio_positivo: number;
  dias_promedio_emision: number | null;
  total_expedientes: number;
}

interface RegistroAuditoria { id: string; fecha: string; id_usuario: number | null; ip: string | null; accion: string; recurso: string; resultado: string }

export default function Panel() {
  const ind = useDatos(() => api.get<Indicadores>("/reportes/indicadores"));
  const [accion, setAccion] = useState("");
  const aud = useDatos(() => api.get<RegistroAuditoria[]>(`/auditoria${accion ? `?accion=${accion}` : ""}`), [accion]);

  if (ind.cargando && !ind.datos) return <Cargando />;
  if (ind.error || !ind.datos) return <Alerta>{ind.error}</Alerta>;
  const i = ind.datos;
  const maxEstado = Math.max(1, ...Object.values(i.por_estado));
  const licencias = i.por_estado.LICENCIA_EMITIDA ?? 0;

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">Indicadores y auditoría</h1>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Kpi etiqueta="Expedientes presentados" valor={i.total_expedientes} />
        <Kpi etiqueta="Licencias emitidas" valor={licencias} />
        <Kpi etiqueta="Días promedio a la emisión" valor={i.dias_promedio_emision ?? "—"} />
        <Kpi etiqueta="Por vencer (≤ 1 día hábil)" valor={i.por_vencer} alerta={i.por_vencer > 0} />
        <Kpi etiqueta="Con silencio positivo" valor={i.silencio_positivo} alerta={i.silencio_positivo > 0} />
      </div>
      <div className="grid gap-5 lg:grid-cols-2">
        <Card titulo="Expedientes por estado">
          <ul className="space-y-2">
            {Object.entries(i.por_estado).filter(([k]) => k !== "BORRADOR").map(([k, v]) => (
              <li key={k} className="grid grid-cols-[10rem_1fr_2.5rem] items-center gap-3 text-sm">
                <span className="truncate text-slate-600">{k.replaceAll("_", " ")}</span>
                <span className="h-2.5 rounded-full bg-slate-100">
                  <span className="block h-2.5 rounded-full bg-blue-800" style={{ width: `${(v / maxEstado) * 100}%` }} />
                </span>
                <span className="text-right font-medium tabular-nums">{v}</span>
              </li>
            ))}
          </ul>
        </Card>
        <Card titulo="Licencias emitidas">
          <div className="space-y-4 text-sm">
            <div>
              <p className="mb-2 text-xs uppercase tracking-wide text-slate-500">Por nivel de riesgo</p>
              <div className="grid grid-cols-4 gap-2">
                {["BAJO", "MEDIO", "ALTO", "MUY_ALTO"].map((n) => (
                  <div key={n} className="rounded-lg bg-slate-50 p-3 text-center">
                    <p className="text-xl font-semibold tabular-nums">{i.licencias_por_riesgo[n] ?? 0}</p>
                    <p className="text-xs text-slate-500">{n.replace("_", " ")}</p>
                  </div>
                ))}
              </div>
            </div>
            <div>
              <p className="mb-2 text-xs uppercase tracking-wide text-slate-500">Por mes</p>
              {i.licencias_por_mes.length ? i.licencias_por_mes.map((m) => (
                <p key={m.mes} className="flex justify-between border-b border-slate-100 py-1"><span>{m.mes}</span><span className="font-medium tabular-nums">{m.total}</span></p>
              )) : <p className="text-slate-500">Sin licencias emitidas aún.</p>}
            </div>
          </div>
        </Card>
      </div>
      <Card titulo="Auditoría de accesos" acciones={
        <select className={`${inputCls} w-56`} value={accion} onChange={(e) => setAccion(e.target.value)}>
          <option value="">Todas las acciones</option>
          {["LOGIN_OK", "LOGIN_FAIL", "DESCARGA_DOCUMENTO", "REGISTRO_SOLICITANTE"].map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
      }>
        {aud.cargando ? <Cargando /> : (
          <Tabla columnas={["Fecha", "Usuario", "Acción", "Recurso", "Resultado", "IP"]}>
            {aud.datos?.map((a) => (
              <tr key={a.id}>
                <td className="px-3 py-1.5 whitespace-nowrap">{fecha(a.fecha, true)}</td>
                <td className="px-3 py-1.5">{a.id_usuario ?? "—"}</td>
                <td className="px-3 py-1.5">{a.accion}</td>
                <td className="px-3 py-1.5">{a.recurso}</td>
                <td className="px-3 py-1.5">{a.resultado}</td>
                <td className="px-3 py-1.5">{a.ip ?? "—"}</td>
              </tr>
            ))}
          </Tabla>
        )}
      </Card>
    </div>
  );
}

function Kpi({ etiqueta, valor, alerta }: { etiqueta: string; valor: number | string; alerta?: boolean }) {
  return (
    <div className={`rounded-xl border bg-white p-4 shadow-sm ${alerta ? "border-amber-300" : "border-slate-200"}`}>
      <p className="text-xs uppercase tracking-wide text-slate-500">{etiqueta}</p>
      <p className={`mt-1 text-3xl font-semibold tabular-nums ${alerta ? "text-amber-700" : "text-slate-900"}`}>{valor}</p>
    </div>
  );
}
