import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import type { Resumen } from "../tipos";
import { Alerta, Card, Cargando, Insignia, Tabla, Vacio, fecha, inputCls, useDatos } from "../components/ui";

const DESCRIPCION: Record<string, string> = {
  MESA_PARTES: "Expedientes presentados y subsanaciones de la etapa de verificación.",
  EVALUADOR: "Expedientes en evaluación de zonificación y subsanaciones de esa etapa.",
  INSPECTOR: "Sus inspecciones programadas y subsanaciones de inspección.",
  JEFE: "Inspecciones por programar, expedientes pendientes de decisión e ITSE posteriores pendientes.",
  ADMIN: "Todos los expedientes presentados.",
};

export default function Bandeja() {
  const { usuario } = useAuth();
  const [estado, setEstado] = useState("");
  const [riesgo, setRiesgo] = useState("");
  const q = new URLSearchParams();
  if (estado) q.set("estado", estado);
  if (riesgo) q.set("riesgo", riesgo);
  const { datos, error, cargando } = useDatos(() => api.get<Resumen[]>(`/bandeja?${q}`), [estado, riesgo]);
  const hoy = new Date().toISOString().slice(0, 10);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold">Bandeja de expedientes</h1>
        <p className="text-sm text-slate-600">{usuario?.roles.map((r) => DESCRIPCION[r]).filter(Boolean).join(" ")}</p>
      </div>
      <Card>
        <div className="mb-4 flex flex-wrap gap-3">
          <select className={`${inputCls} w-56`} value={estado} onChange={(e) => setEstado(e.target.value)}>
            <option value="">Todos los estados</option>
            {["PRESENTADO", "EN_EVALUACION", "EN_INSPECCION", "SUBSANADO", "PENDIENTE_DECISION", "LICENCIA_EMITIDA", "OBSERVADO"].map((e) => (
              <option key={e} value={e}>{e.replaceAll("_", " ")}</option>
            ))}
          </select>
          <select className={`${inputCls} w-48`} value={riesgo} onChange={(e) => setRiesgo(e.target.value)}>
            <option value="">Todos los riesgos</option>
            {["BAJO", "MEDIO", "ALTO", "MUY_ALTO"].map((r) => <option key={r} value={r}>{r.replace("_", " ")}</option>)}
          </select>
        </div>
        {cargando ? <Cargando /> : error ? <Alerta>{error}</Alerta> : !datos?.length ? (
          <Vacio>No hay expedientes pendientes en su bandeja.</Vacio>
        ) : (
          <Tabla columnas={["Expediente", "Solicitante", "Establecimiento", "Riesgo", "Estado", "Fecha límite", ""]}>
            {datos.map((s) => {
              const vencido = s.fecha_limite_evaluacion && s.fecha_limite_evaluacion < hoy && s.estado !== "LICENCIA_EMITIDA";
              return (
                <tr key={s.id_solicitud} className="hover:bg-slate-50">
                  <td className="px-3 py-2 font-medium">{s.codigo_expediente}</td>
                  <td className="px-3 py-2">{s.solicitante}</td>
                  <td className="px-3 py-2">{s.establecimiento}</td>
                  <td className="px-3 py-2"><Insignia valor={s.nivel_riesgo} /></td>
                  <td className="px-3 py-2">
                    <Insignia valor={s.estado} />
                    {s.estado === "LICENCIA_EMITIDA" && <span className="ml-1 text-xs text-slate-500">ITSE posterior</span>}
                  </td>
                  <td className={`px-3 py-2 ${vencido ? "font-medium text-red-700" : ""}`}>{fecha(s.fecha_limite_evaluacion)}</td>
                  <td className="px-3 py-2 text-right"><Link className="text-blue-800 hover:underline" to={`/expedientes/${s.id_solicitud}`}>Atender →</Link></td>
                </tr>
              );
            })}
          </Tabla>
        )}
      </Card>
    </div>
  );
}
