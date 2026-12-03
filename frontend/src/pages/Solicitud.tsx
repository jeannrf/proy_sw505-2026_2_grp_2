import { useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, mensajeError } from "../api";
import type { Detalle, RequisitoInfo } from "../tipos";
import { BotonDocumento, DatosGenerales, Encabezado, LineaTiempo, ListaObservaciones, Resultados } from "../components/ExpedienteInfo";
import { Alerta, Boton, Campo, Card, Cargando, Insignia, fecha, inputCls, soles, useDatos } from "../components/ui";

const GENERADO = "DJ_SOLICITUD";

export default function SolicitudPage() {
  const { id } = useParams();
  const navegar = useNavigate();
  const { datos: d, error, cargando, recargar } = useDatos(() => api.get<Detalle>(`/solicitudes/${id}`), [id]);
  const [msg, setMsg] = useState<{ tipo: "error" | "exito"; texto: string } | null>(null);

  if (cargando && !d) return <Cargando />;
  if (error || !d) return <Alerta>{error}</Alerta>;

  const aviso = (tipo: "error" | "exito", texto: string) => { setMsg({ tipo, texto }); window.scrollTo({ top: 0, behavior: "smooth" }); };

  return (
    <div className="space-y-5">
      <Encabezado d={d} />
      {msg && <Alerta tipo={msg.tipo}>{msg.texto}</Alerta>}
      {d.estado === "BORRADOR" && <Asistente d={d} recargar={recargar} aviso={aviso} onEliminado={() => navegar("/mis-solicitudes")} />}
      {d.estado === "OBSERVADO" && <Subsanacion d={d} recargar={recargar} aviso={aviso} />}
      {d.estado === "SUBSANADO" && <Alerta tipo="info">Su subsanación fue enviada y está en revisión por el área que lo observó.</Alerta>}
      <Resultados d={d} />
      <ListaObservaciones d={d} />
      {d.estado !== "BORRADOR" && <Requisitos reqs={d.requisitos} />}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2"><DatosGenerales d={d} /></div>
        <LineaTiempo d={d} />
      </div>
    </div>
  );
}

function Requisitos({ reqs, onSubir, subiendo }: {
  reqs: RequisitoInfo[]; onSubir?: (r: RequisitoInfo, f: File) => void; subiendo?: number | null;
}) {
  return (
    <Card titulo="Requisitos">
      <ul className="divide-y divide-slate-100">
        {reqs.map((r) => (
          <li key={r.id_req_solicitud} className="flex flex-wrap items-center justify-between gap-3 py-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-slate-800">
                {r.descripcion} {!r.obligatorio && <span className="font-normal text-slate-400">(opcional)</span>}
              </p>
              {r.comentario_verificacion && <p className="text-xs text-amber-700">{r.comentario_verificacion}</p>}
              <div className="mt-1 flex flex-wrap gap-1">{r.documentos.map((doc) => <BotonDocumento key={doc.id_documento} doc={doc} />)}</div>
            </div>
            <div className="flex items-center gap-2">
              <Insignia valor={r.estado} />
              {onSubir && r.codigo !== GENERADO && (
                <label className={`cursor-pointer rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium hover:bg-slate-50 ${subiendo === r.id_req_solicitud ? "opacity-50" : ""}`}>
                  {subiendo === r.id_req_solicitud ? "Subiendo…" : r.documentos.length ? "Reemplazar / añadir" : "Adjuntar"}
                  <input type="file" accept=".pdf,.jpg,.jpeg,.png" className="hidden"
                    onChange={(e) => { const f = e.target.files?.[0]; if (f) onSubir(r, f); e.target.value = ""; }} />
                </label>
              )}
              {r.codigo === GENERADO && onSubir && <span className="text-xs text-slate-500">Se genera al presentar</span>}
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-slate-500">Formatos PDF, JPG o PNG de hasta 10 MB. Se guarda la huella SHA-256 de cada archivo.</p>
    </Card>
  );
}

function Asistente({ d, recargar, aviso, onEliminado }: {
  d: Detalle; recargar: () => void; aviso: (t: "error" | "exito", m: string) => void; onEliminado: () => void;
}) {
  const [subiendo, setSubiendo] = useState<number | null>(null);
  const [tarjeta, setTarjeta] = useState("4111 1111 1111 1111");
  const [pagando, setPagando] = useState(false);
  const [acepta, setAcepta] = useState(false);
  const [presentando, setPresentando] = useState(false);

  const faltan = d.requisitos.filter((r) => r.obligatorio && r.codigo !== GENERADO && r.estado === "PENDIENTE");
  const rechazados = d.pagos.filter((p) => p.estado === "RECHAZADO").length;

  async function subir(r: RequisitoInfo, f: File) {
    setSubiendo(r.id_req_solicitud);
    try {
      const fd = new FormData();
      fd.append("archivo", f);
      fd.append("id_req_solicitud", String(r.id_req_solicitud));
      await api.subir(`/solicitudes/${d.id_solicitud}/documentos`, fd);
      recargar();
    } catch (e) {
      aviso("error", mensajeError(e));
    } finally {
      setSubiendo(null);
    }
  }

  async function pagar() {
    setPagando(true);
    try {
      const r = await api.post<{ codigo_operacion: string }>(`/solicitudes/${d.id_solicitud}/pagos`, { numero_tarjeta: tarjeta });
      aviso("exito", `Pago confirmado. Operación ${r.codigo_operacion}`);
    } catch (e) {
      aviso("error", mensajeError(e));
    } finally {
      setPagando(false);
      recargar();
    }
  }

  async function presentar() {
    setPresentando(true);
    try {
      const r = await api.post<{ codigo_expediente: string; fecha_limite_evaluacion: string }>(
        `/solicitudes/${d.id_solicitud}/presentar`, { acepta_declaracion: acepta });
      aviso("exito", `Expediente ${r.codigo_expediente} presentado. Fecha límite de evaluación: ${fecha(r.fecha_limite_evaluacion)}. Descargue su cargo abajo.`);
      recargar();
    } catch (e) {
      aviso("error", mensajeError(e));
    } finally {
      setPresentando(false);
    }
  }

  async function eliminar() {
    if (!confirm("¿Eliminar este borrador? Esta acción no se puede deshacer.")) return;
    try { await api.del(`/solicitudes/${d.id_solicitud}`); onEliminado(); } catch (e) { aviso("error", mensajeError(e)); }
  }

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-3">
        <Paso n={1} titulo="Adjuntar requisitos" hecho={faltan.length === 0} />
        <Paso n={2} titulo="Pagar derecho de trámite" hecho={d.pago_confirmado} />
        <Paso n={3} titulo="Declaración jurada y presentación" hecho={false} />
      </div>

      <Requisitos reqs={d.requisitos} onSubir={subir} subiendo={subiendo} />

      <Card titulo={`Pago del derecho de trámite · ${soles(d.costo_derecho)}`}>
        {d.pago_confirmado ? (
          <Alerta tipo="exito">Pago confirmado · operación {d.pagos.find((p) => p.estado === "CONFIRMADO")?.codigo_operacion}</Alerta>
        ) : (
          <div className="flex flex-wrap items-end gap-3">
            <div className="w-72">
              <Campo etiqueta="Número de tarjeta (pasarela simulada)" ayuda="Una tarjeta que termina en 0000 es rechazada">
                <input className={inputCls} value={tarjeta} onChange={(e) => setTarjeta(e.target.value)} />
              </Campo>
            </div>
            <Boton onClick={pagar} cargando={pagando} className="mb-[22px]">Pagar {soles(d.costo_derecho)}</Boton>
            {rechazados > 0 && <p className="mb-[22px] text-xs text-red-600">{rechazados} intento(s) rechazado(s)</p>}
          </div>
        )}
      </Card>

      <Card titulo="Declaración jurada y presentación">
        <label className="flex items-start gap-3 text-sm">
          <input type="checkbox" className="mt-1" checked={acepta} onChange={(e) => setAcepta(e.target.checked)} />
          <span>Declaro bajo juramento que la información consignada y los documentos adjuntos son verdaderos, y que el
            establecimiento cumple las condiciones de seguridad declaradas, conforme a la Ley N.° 28976.</span>
        </label>
        {faltan.length > 0 && <p className="mt-3 text-sm text-amber-700">Faltan: {faltan.map((r) => r.codigo).join(", ")}</p>}
        <div className="mt-4 flex flex-wrap gap-2">
          <Boton onClick={presentar} cargando={presentando} disabled={!acepta || faltan.length > 0 || !d.pago_confirmado}>Presentar expediente</Boton>
          <Boton variante="secundario" onClick={eliminar} disabled={d.pago_confirmado}>Eliminar borrador</Boton>
        </div>
      </Card>
    </div>
  );
}

function Paso({ n, titulo, hecho }: { n: number; titulo: string; hecho: boolean }) {
  return (
    <div className={`flex items-center gap-3 rounded-lg border p-3 ${hecho ? "border-emerald-200 bg-emerald-50" : "border-slate-200 bg-white"}`}>
      <span className={`grid h-8 w-8 place-items-center rounded-full text-sm font-bold ${hecho ? "bg-emerald-600 text-white" : "bg-slate-200 text-slate-700"}`}>
        {hecho ? "✓" : n}
      </span>
      <span className="text-sm font-medium">{titulo}</span>
    </div>
  );
}

function Subsanacion({ d, recargar, aviso }: { d: Detalle; recargar: () => void; aviso: (t: "error" | "exito", m: string) => void }) {
  const abiertas = d.observaciones.filter((o) => o.estado === "ABIERTA" || o.estado === "REITERADA");
  const [resp, setResp] = useState<Record<string, { texto: string; docs: number[] }>>({});
  const [subiendo, setSubiendo] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function adjuntar(idObs: string, f: File) {
    setSubiendo(idObs);
    try {
      const fd = new FormData();
      fd.append("archivo", f);
      const r = await api.subir<{ id_documento: number }>(`/solicitudes/${d.id_solicitud}/documentos`, fd);
      setResp((p) => ({ ...p, [idObs]: { texto: p[idObs]?.texto ?? "", docs: [...(p[idObs]?.docs ?? []), r.id_documento] } }));
    } catch (e) {
      aviso("error", mensajeError(e));
    } finally {
      setSubiendo(null);
    }
  }

  async function enviar() {
    setEnviando(true);
    try {
      await api.post(`/solicitudes/${d.id_solicitud}/subsanacion`, {
        respuestas: abiertas.map((o) => ({ id_observacion: o.id, texto: resp[o.id]?.texto ?? "", ids_documento: resp[o.id]?.docs ?? [] })),
      });
      aviso("exito", "Subsanación enviada.");
      recargar();
    } catch (e) {
      aviso("error", mensajeError(e));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <Card titulo={`Subsanar observaciones · plazo hasta ${fecha(d.fecha_limite_subsanacion)}`}>
      <div className="space-y-4">
        {abiertas.map((o) => (
          <div key={o.id} className="rounded-lg border border-amber-200 bg-amber-50/50 p-4">
            <p className="text-sm font-medium">{o.etapa}{o.codigo_requisito && ` · ${o.codigo_requisito}`}: {o.texto}</p>
            <textarea className={`${inputCls} mt-2`} rows={2} placeholder="Su respuesta…" value={resp[o.id]?.texto ?? ""}
              onChange={(e) => setResp({ ...resp, [o.id]: { texto: e.target.value, docs: resp[o.id]?.docs ?? [] } })} />
            <div className="mt-2 flex items-center gap-3 text-xs">
              <label className="cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-medium hover:bg-slate-50">
                {subiendo === o.id ? "Subiendo…" : "Adjuntar documento"}
                <input type="file" accept=".pdf,.jpg,.jpeg,.png" className="hidden"
                  onChange={(e) => { const f = e.target.files?.[0]; if (f) adjuntar(o.id, f); e.target.value = ""; }} />
              </label>
              {(resp[o.id]?.docs.length ?? 0) > 0 && <span className="text-emerald-700">{resp[o.id].docs.length} documento(s) adjunto(s)</span>}
            </div>
          </div>
        ))}
        <Boton onClick={enviar} cargando={enviando} disabled={abiertas.some((o) => (resp[o.id]?.texto ?? "").trim().length < 3)}>
          Enviar subsanación
        </Boton>
      </div>
    </Card>
  );
}
