import { useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, mensajeError } from "../api";
import type { Catalogos, Resumen } from "../tipos";
import { Alerta, Boton, Campo, Card, Cargando, Insignia, Tabla, Vacio, fecha, inputCls, soles, useDatos } from "../components/ui";

interface Est { id_establecimiento: number; nombre_comercial: string; nivel_riesgo_calculado: string }
interface Req { codigo: string; descripcion: string; obligatorio: boolean }

export default function MisSolicitudes() {
  const navegar = useNavigate();
  const lista = useDatos(() => api.get<Resumen[]>("/mis-solicitudes"));
  const ests = useDatos(() => api.get<Est[]>("/establecimientos"));
  const cat = useDatos(() => api.get<Catalogos>("/catalogos"));
  const [nueva, setNueva] = useState({ id_establecimiento: "", id_procedimiento: "", fecha_fin_vigencia: "" });
  const [reqs, setReqs] = useState<Req[]>([]);
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(false);

  const proc = cat.datos?.procedimientos.find((p) => String(p.id_procedimiento) === nueva.id_procedimiento);

  // RF-302: mostrar los requisitos aplicables antes de crear la solicitud
  useEffect(() => {
    if (!nueva.id_establecimiento || !nueva.id_procedimiento) { setReqs([]); return; }
    api.get<Req[]>(`/establecimientos/${nueva.id_establecimiento}/requisitos/${nueva.id_procedimiento}`).then(setReqs).catch(() => setReqs([]));
  }, [nueva.id_establecimiento, nueva.id_procedimiento]);

  async function crear(e: FormEvent) {
    e.preventDefault();
    setCargando(true);
    setError("");
    try {
      const r = await api.post<{ id_solicitud: number }>("/solicitudes", {
        id_establecimiento: Number(nueva.id_establecimiento),
        id_procedimiento: Number(nueva.id_procedimiento),
        fecha_fin_vigencia: proc?.codigo === "LF_TEMPORAL" ? nueva.fecha_fin_vigencia : null,
      });
      navegar(`/solicitudes/${r.id_solicitud}`);
    } catch (err) {
      setError(mensajeError(err));
    } finally {
      setCargando(false);
    }
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Mis trámites</h1>

      <Card titulo="Iniciar solicitud de licencia">
        {ests.datos && ests.datos.length === 0 ? (
          <Alerta tipo="info">Primero registre su establecimiento en <Link className="font-medium underline" to="/establecimientos">Mis establecimientos</Link>.</Alerta>
        ) : (
          <form onSubmit={crear} className="space-y-4">
            <Alerta>{error}</Alerta>
            <div className="grid gap-4 sm:grid-cols-3">
              <Campo etiqueta="Establecimiento">
                <select className={inputCls} required value={nueva.id_establecimiento} onChange={(e) => setNueva({ ...nueva, id_establecimiento: e.target.value })}>
                  <option value="">Seleccione…</option>
                  {ests.datos?.map((x) => <option key={x.id_establecimiento} value={x.id_establecimiento}>{x.nombre_comercial} ({x.nivel_riesgo_calculado})</option>)}
                </select>
              </Campo>
              <Campo etiqueta="Procedimiento">
                <select className={inputCls} required value={nueva.id_procedimiento} onChange={(e) => setNueva({ ...nueva, id_procedimiento: e.target.value })}>
                  <option value="">Seleccione…</option>
                  {cat.datos?.procedimientos.map((p) => <option key={p.id_procedimiento} value={p.id_procedimiento}>{p.nombre} · {soles(p.costo_derecho)}</option>)}
                </select>
              </Campo>
              {proc?.codigo === "LF_TEMPORAL" && (
                <Campo etiqueta="Vigencia hasta">
                  <input type="date" className={inputCls} required value={nueva.fecha_fin_vigencia} onChange={(e) => setNueva({ ...nueva, fecha_fin_vigencia: e.target.value })} />
                </Campo>
              )}
            </div>
            {reqs.length > 0 && (
              <div className="rounded-lg bg-slate-50 p-4 text-sm">
                <p className="mb-2 font-medium">Requisitos que deberá adjuntar:</p>
                <ul className="list-inside list-disc space-y-1 text-slate-700">
                  {reqs.map((r) => <li key={r.codigo}>{r.descripcion} {!r.obligatorio && <span className="text-slate-400">(opcional)</span>}</li>)}
                </ul>
              </div>
            )}
            <Boton type="submit" cargando={cargando}>Crear solicitud</Boton>
          </form>
        )}
      </Card>

      <Card titulo="Mis expedientes">
        {lista.cargando ? <Cargando /> : lista.error ? <Alerta>{lista.error}</Alerta> : !lista.datos?.length ? (
          <Vacio>No tiene trámites.</Vacio>
        ) : (
          <Tabla columnas={["Expediente", "Establecimiento", "Procedimiento", "Estado", "Fecha límite", ""]}>
            {lista.datos.map((s) => (
              <tr key={s.id_solicitud}>
                <td className="px-3 py-2 font-medium">{s.codigo_expediente ?? `Borrador #${s.id_solicitud}`}</td>
                <td className="px-3 py-2">{s.establecimiento}</td>
                <td className="px-3 py-2">{s.procedimiento}</td>
                <td className="px-3 py-2"><Insignia valor={s.estado} /></td>
                <td className="px-3 py-2">
                  {s.estado === "OBSERVADO" ? <span className="text-amber-700">Subsanar hasta {fecha(s.fecha_limite_subsanacion)}</span> : fecha(s.fecha_limite_evaluacion)}
                </td>
                <td className="px-3 py-2 text-right"><Link className="text-blue-800 hover:underline" to={`/solicitudes/${s.id_solicitud}`}>Abrir →</Link></td>
              </tr>
            ))}
          </Tabla>
        )}
      </Card>
    </div>
  );
}
