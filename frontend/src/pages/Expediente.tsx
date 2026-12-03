import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, mensajeError } from "../api";
import { useAuth } from "../auth";
import type { Detalle } from "../tipos";
import { BotonDocumento, DatosGenerales, Encabezado, LineaTiempo, ListaObservaciones, Resultados } from "../components/ExpedienteInfo";
import { Alerta, Boton, Campo, Card, Cargando, Insignia, inputCls, useDatos } from "../components/ui";

type Aviso = (tipo: "error" | "exito", texto: string) => void;
interface Props { d: Detalle; listo: () => void; aviso: Aviso }

const ROL_ETAPA: Record<string, string> = { VERIFICACION: "MESA_PARTES", EVALUACION: "EVALUADOR", INSPECCION: "INSPECTOR" };

export default function Expediente() {
  const { id } = useParams();
  const { usuario, tiene } = useAuth();
  const { datos: d, error, cargando, recargar } = useDatos(() => api.get<Detalle>(`/solicitudes/${id}`), [id]);
  const [msg, setMsg] = useState<{ tipo: "error" | "exito"; texto: string } | null>(null);

  if (cargando && !d) return <Cargando />;
  if (error || !d) return <Alerta>{error}</Alerta>;

  const aviso: Aviso = (tipo, texto) => { setMsg({ tipo, texto }); window.scrollTo({ top: 0, behavior: "smooth" }); };
  const listo = () => { recargar(); };
  const props = { d, listo, aviso };
  const miInspeccion = d.inspecciones.find((i) => i.estado === "PROGRAMADA" && i.id_inspector === usuario?.id_usuario);
  const hayProgramada = d.inspecciones.some((i) => i.estado === "PROGRAMADA");
  const posteriorPendiente = d.estado === "LICENCIA_EMITIDA" && d.tipo_itse === "POSTERIOR" &&
    !d.inspecciones.some((i) => i.tipo === "POSTERIOR" && i.estado !== "CANCELADA");

  const acciones = [
    d.estado === "PRESENTADO" && tiene("MESA_PARTES") && <Verificacion key="v" {...props} />,
    d.estado === "EN_EVALUACION" && tiene("EVALUADOR") && <Zonificacion key="z" {...props} />,
    d.estado === "EN_EVALUACION" && tiene("EVALUADOR") && <Observar key="o" {...props} />,
    ((d.estado === "EN_INSPECCION" && !hayProgramada) || posteriorPendiente) && tiene("JEFE") && <Programar key="p" {...props} />,
    miInspeccion && <RegistrarInspeccion key="i" {...props} idInspeccion={miInspeccion.id_inspeccion} tipo={miInspeccion.tipo} />,
    d.estado === "SUBSANADO" && d.etapa_observada && tiene(ROL_ETAPA[d.etapa_observada]) && <Revision key="r" {...props} />,
    d.estado === "PENDIENTE_DECISION" && tiene("JEFE") && <Decision key="d" {...props} />,
  ].filter(Boolean);

  return (
    <div className="space-y-5">
      <Link to="/bandeja" className="text-sm text-blue-800 hover:underline">← Volver a la bandeja</Link>
      <Encabezado d={d} />
      {msg && <Alerta tipo={msg.tipo}>{msg.texto}</Alerta>}
      {acciones.length > 0 ? acciones : <Alerta tipo="info">No hay acciones pendientes para su rol en este expediente.</Alerta>}
      <Resultados d={d} />
      <ListaObservaciones d={d} />
      {d.estado !== "PRESENTADO" && (
        <Card titulo="Requisitos presentados">
          <ul className="divide-y divide-slate-100">
            {d.requisitos.map((r) => (
              <li key={r.id_req_solicitud} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
                <span>{r.descripcion}</span>
                <span className="flex flex-wrap items-center gap-1">
                  {r.documentos.map((doc) => <BotonDocumento key={doc.id_documento} doc={doc} />)} <Insignia valor={r.estado} />
                </span>
              </li>
            ))}
          </ul>
          {d.documentos_subsanacion.length > 0 && (
            <div className="mt-3 flex flex-wrap gap-1 border-t border-slate-100 pt-3">
              <span className="text-xs text-slate-500">Documentos de subsanación:</span>
              {d.documentos_subsanacion.map((doc) => <BotonDocumento key={doc.id_documento} doc={doc} />)}
            </div>
          )}
        </Card>
      )}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="lg:col-span-2"><DatosGenerales d={d} /></div>
        <LineaTiempo d={d} />
      </div>
    </div>
  );
}

// ------------------------------------------------------------- CUS-07 Verificar requisitos
function Verificacion({ d, listo, aviso }: Props) {
  const [marcas, setMarcas] = useState<Record<number, { conforme: boolean; comentario: string }>>(() =>
    Object.fromEntries(d.requisitos.map((r) => [r.id_req_solicitud, { conforme: true, comentario: "" }])));
  const [enviando, setEnviando] = useState(false);
  const poderVencido = d.solicitante_detalle.representantes.some((r) => r.poder_vencido);

  async function enviar() {
    setEnviando(true);
    try {
      const r = await api.put<{ estado: string }>(`/solicitudes/${d.id_solicitud}/verificacion`, {
        requisitos: Object.entries(marcas).map(([id, m]) => ({ id_req_solicitud: Number(id), conforme: m.conforme, comentario: m.comentario || null })),
      });
      aviso("exito", r.estado === "OBSERVADO" ? "Expediente observado. Se notificó al solicitante." : "Requisitos conformes. El expediente pasó a evaluación.");
      listo();
    } catch (e) { aviso("error", mensajeError(e)); } finally { setEnviando(false); }
  }

  return (
    <Card titulo="Verificar requisitos (mesa de partes)">
      {poderVencido && <div className="mb-3"><Alerta tipo="aviso">La vigencia de poder del representante tiene más de 30 días: se sugiere observarla.</Alerta></div>}
      <ul className="divide-y divide-slate-100">
        {d.requisitos.map((r) => {
          const m = marcas[r.id_req_solicitud];
          return (
            <li key={r.id_req_solicitud} className="py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="text-sm font-medium">{r.descripcion} {!r.obligatorio && <span className="text-slate-400">(opcional)</span>}</p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {r.documentos.length ? r.documentos.map((doc) => <BotonDocumento key={doc.id_documento} doc={doc} />) :
                      <span className="text-xs text-slate-400">{r.codigo === "DJ_SOLICITUD" ? "Declaración aceptada electrónicamente" : "Sin documento"}</span>}
                  </div>
                </div>
                <div className="flex gap-1">
                  {[true, false].map((c) => (
                    <button key={String(c)} type="button" onClick={() => setMarcas({ ...marcas, [r.id_req_solicitud]: { ...m, conforme: c } })}
                      className={`rounded-md px-3 py-1 text-xs font-medium ${m.conforme === c ? (c ? "bg-emerald-600 text-white" : "bg-amber-500 text-white") : "border border-slate-300"}`}>
                      {c ? "Conforme" : "Observar"}
                    </button>
                  ))}
                </div>
              </div>
              {!m.conforme && (
                <input className={`${inputCls} mt-2`} placeholder="Motivo de la observación (mín. 5 caracteres)" value={m.comentario}
                  onChange={(e) => setMarcas({ ...marcas, [r.id_req_solicitud]: { ...m, comentario: e.target.value } })} />
              )}
            </li>
          );
        })}
      </ul>
      <Boton className="mt-4" onClick={enviar} cargando={enviando}>Confirmar verificación</Boton>
    </Card>
  );
}

// ------------------------------------------------------------- CUS-08 Zonificación
interface Sugerencia { resultado_sugerido: string; zona: { codigo: string; descripcion: string }; giro: { codigo: string; descripcion: string }; observacion: string }

function Zonificacion({ d, listo, aviso }: Props) {
  const [sug, setSug] = useState<Sugerencia | null>(null);
  const [resultado, setResultado] = useState("");
  const [sustento, setSustento] = useState("");
  const [reclasificar, setReclasificar] = useState("");
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    api.get<Sugerencia>(`/solicitudes/${d.id_solicitud}/zonificacion/sugerencia`).then((s) => {
      setSug(s);
      if (s.resultado_sugerido !== "NO_REGISTRADO") setResultado(s.resultado_sugerido);
    }).catch((e) => aviso("error", mensajeError(e)));
  }, [d.id_solicitud]); // eslint-disable-line react-hooks/exhaustive-deps

  async function enviar() {
    setEnviando(true);
    try {
      const r = await api.put<{ estado: string }>(`/solicitudes/${d.id_solicitud}/zonificacion`, {
        resultado, sustento, nivel_riesgo_reclasificado: reclasificar || null,
      });
      aviso("exito", `Evaluación registrada. Nuevo estado: ${r.estado.replaceAll("_", " ")}`);
      listo();
    } catch (e) { aviso("error", mensajeError(e)); } finally { setEnviando(false); }
  }

  return (
    <Card titulo="Evaluar zonificación y compatibilidad de uso">
      {sug && (
        <div className="mb-4 rounded-lg bg-slate-50 p-4 text-sm">
          <p>Zona <strong>{sug.zona.codigo}</strong> ({sug.zona.descripcion}) · Giro <strong>{sug.giro.codigo}</strong> ({sug.giro.descripcion})</p>
          <p className="mt-1">Resultado sugerido por la tabla: <Insignia valor={sug.resultado_sugerido === "COMPATIBLE" ? "FAVORABLE" : "DESFAVORABLE"} texto={sug.resultado_sugerido} /></p>
          {sug.resultado_sugerido === "NO_REGISTRADO" && <p className="mt-1 text-amber-700">La combinación no figura en la tabla: decida manualmente con sustento.</p>}
        </div>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo etiqueta="Resultado">
          <select className={inputCls} value={resultado} onChange={(e) => setResultado(e.target.value)}>
            <option value="">Seleccione…</option>
            <option value="COMPATIBLE">COMPATIBLE</option>
            <option value="NO_COMPATIBLE">NO COMPATIBLE (propone denegatoria)</option>
          </select>
        </Campo>
        <Campo etiqueta="Reclasificar riesgo (opcional)" ayuda={`Actual: ${d.nivel_riesgo}`}>
          <select className={inputCls} value={reclasificar} onChange={(e) => setReclasificar(e.target.value)}>
            <option value="">Mantener</option>
            {["BAJO", "MEDIO", "ALTO", "MUY_ALTO"].map((n) => <option key={n} value={n}>{n.replace("_", " ")}</option>)}
          </select>
        </Campo>
        <div className="sm:col-span-2">
          <Campo etiqueta="Sustento (mín. 10 caracteres)">
            <textarea className={inputCls} rows={3} value={sustento} onChange={(e) => setSustento(e.target.value)} />
          </Campo>
        </div>
      </div>
      <Boton className="mt-4" onClick={enviar} cargando={enviando} disabled={!resultado || sustento.trim().length < 10}>Registrar evaluación</Boton>
    </Card>
  );
}

function Observar({ d, listo, aviso }: Props) {
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  async function enviar() {
    setEnviando(true);
    try {
      await api.post(`/solicitudes/${d.id_solicitud}/observaciones`, { observaciones: [{ texto }] });
      aviso("exito", "Observación registrada. El plazo de evaluación queda suspendido.");
      listo();
    } catch (e) { aviso("error", mensajeError(e)); } finally { setEnviando(false); }
  }
  return (
    <Card titulo="¿Falta información? Observar el expediente">
      <textarea className={inputCls} rows={2} placeholder="Describa la información que falta…" value={texto} onChange={(e) => setTexto(e.target.value)} />
      <Boton variante="secundario" className="mt-3" onClick={enviar} cargando={enviando} disabled={texto.trim().length < 5}>Registrar observación</Boton>
    </Card>
  );
}

// ------------------------------------------------------------- CUS-09 Programar inspección
function Programar({ d, listo, aviso }: Props) {
  const [inspectores, setInspectores] = useState<{ id_usuario: number; nombres: string }[]>([]);
  const [idInspector, setIdInspector] = useState("");
  const [fechaHora, setFechaHora] = useState("");
  const [enviando, setEnviando] = useState(false);
  useEffect(() => { api.get<typeof inspectores>("/usuarios/inspectores").then(setInspectores).catch(() => {}); }, []);

  async function enviar() {
    setEnviando(true);
    try {
      await api.post(`/solicitudes/${d.id_solicitud}/inspecciones`, {
        id_inspector: Number(idInspector), fecha_programada: `${fechaHora}:00-05:00`,
      });
      aviso("exito", "Inspección programada y notificada.");
      listo();
    } catch (e) { aviso("error", mensajeError(e)); } finally { setEnviando(false); }
  }
  return (
    <Card titulo={`Programar ITSE ${d.estado === "LICENCIA_EMITIDA" ? "posterior" : "previa"}`}>
      <div className="grid gap-4 sm:grid-cols-2">
        <Campo etiqueta="Inspector">
          <select className={inputCls} value={idInspector} onChange={(e) => setIdInspector(e.target.value)}>
            <option value="">Seleccione…</option>
            {inspectores.map((i) => <option key={i.id_usuario} value={i.id_usuario}>{i.nombres}</option>)}
          </select>
        </Campo>
        <Campo etiqueta="Fecha y hora"><input type="datetime-local" className={inputCls} value={fechaHora} onChange={(e) => setFechaHora(e.target.value)} /></Campo>
      </div>
      <Boton className="mt-4" onClick={enviar} cargando={enviando} disabled={!idInspector || !fechaHora}>Programar</Boton>
    </Card>
  );
}

// ------------------------------------------------------------- CUS-10 Registrar inspección
interface Plantilla { nombre: string; items: { codigo: string; pregunta: string }[] }

function RegistrarInspeccion({ d, listo, aviso, idInspeccion, tipo }: Props & { idInspeccion: number; tipo: string }) {
  const [plantilla, setPlantilla] = useState<Plantilla | null>(null);
  const [resp, setResp] = useState<Record<string, { respuesta: string; comentario: string; fotos: number[] }>>({});
  const [observaciones, setObservaciones] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [subiendo, setSubiendo] = useState<string | null>(null);

  useEffect(() => {
    api.get<Plantilla>(`/inspecciones/${idInspeccion}/plantilla`).then((p) => {
      setPlantilla(p);
      setResp(Object.fromEntries(p.items.map((i) => [i.codigo, { respuesta: "CUMPLE", comentario: "", fotos: [] }])));
    }).catch((e) => aviso("error", mensajeError(e)));
  }, [idInspeccion]); // eslint-disable-line react-hooks/exhaustive-deps

  async function subirFoto(codigo: string, f: File) {
    setSubiendo(codigo);
    try {
      const fd = new FormData();
      fd.append("archivo", f);
      const r = await api.subir<{ id_documento: number }>(`/inspecciones/${idInspeccion}/fotos`, fd);
      setResp((p) => ({ ...p, [codigo]: { ...p[codigo], fotos: [...p[codigo].fotos, r.id_documento] } }));
    } catch (e) { aviso("error", mensajeError(e)); } finally { setSubiendo(null); }
  }

  const incumple = Object.values(resp).some((r) => r.respuesta === "NO_CUMPLE");
  const resultado = incumple ? "DESFAVORABLE" : "FAVORABLE";

  async function enviar() {
    setEnviando(true);
    try {
      await api.put(`/inspecciones/${idInspeccion}/resultado`, {
        items: plantilla!.items.map((i) => ({ codigo: i.codigo, pregunta: i.pregunta, respuesta: resp[i.codigo].respuesta,
          comentario: resp[i.codigo].comentario || null, ids_foto: resp[i.codigo].fotos })),
        resultado,
        observaciones: observaciones.split("\n").map((s) => s.trim()).filter((s) => s.length >= 5),
      });
      aviso("exito", `Inspección registrada como ${resultado}.`);
      listo();
    } catch (e) { aviso("error", mensajeError(e)); } finally { setEnviando(false); }
  }

  if (!plantilla) return <Card titulo="Registrar inspección"><Cargando /></Card>;
  return (
    <Card titulo={`Registrar ITSE ${tipo.toLowerCase()} · checklist «${plantilla.nombre}»`}>
      <ul className="divide-y divide-slate-100">
        {plantilla.items.map((i) => (
          <li key={i.codigo} className="flex flex-wrap items-center justify-between gap-2 py-2">
            <span className="text-sm"><span className="text-xs text-slate-400">{i.codigo}</span> {i.pregunta}</span>
            <div className="flex items-center gap-1">
              <label className="cursor-pointer rounded-md border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50" title="Adjuntar foto (JPG/PNG)">
                {subiendo === i.codigo ? "…" : `📷 ${resp[i.codigo]?.fotos.length || ""}`}
                <input type="file" accept=".jpg,.jpeg,.png" className="hidden"
                  onChange={(e) => { const f = e.target.files?.[0]; if (f) subirFoto(i.codigo, f); e.target.value = ""; }} />
              </label>
              {["CUMPLE", "NO_CUMPLE", "NO_APLICA"].map((op) => (
                <button key={op} type="button" onClick={() => setResp({ ...resp, [i.codigo]: { ...resp[i.codigo], respuesta: op } })}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium ${resp[i.codigo]?.respuesta === op ? (op === "CUMPLE" ? "bg-emerald-600 text-white" : op === "NO_CUMPLE" ? "bg-red-600 text-white" : "bg-slate-500 text-white") : "border border-slate-300"}`}>
                  {op.replace("_", " ")}
                </button>
              ))}
            </div>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-sm">Resultado: <Insignia valor={resultado} /></p>
      {incumple && d.estado === "EN_INSPECCION" && (
        <Campo etiqueta="Observaciones para el solicitante (una por línea)">
          <textarea className={inputCls} rows={3} value={observaciones} onChange={(e) => setObservaciones(e.target.value)} />
        </Campo>
      )}
      <Boton className="mt-4" onClick={enviar} cargando={enviando}>Registrar resultado</Boton>
    </Card>
  );
}

// ------------------------------------------------------------- CUS-11 Revisar subsanación
function Revision({ d, listo, aviso }: Props) {
  const respondidas = d.observaciones.filter((o) => o.estado === "RESPONDIDA");
  const [revs, setRevs] = useState<Record<string, { levantada: boolean; comentario: string }>>(() =>
    Object.fromEntries(respondidas.map((o) => [o.id, { levantada: true, comentario: "" }])));
  const [enviando, setEnviando] = useState(false);

  async function enviar() {
    setEnviando(true);
    try {
      const r = await api.put<{ estado: string }>(`/solicitudes/${d.id_solicitud}/observaciones/revision`, {
        revisiones: Object.entries(revs).map(([id, v]) => ({ id_observacion: id, levantada: v.levantada, comentario: v.comentario || null })),
      });
      aviso("exito", `Revisión registrada. Estado: ${r.estado.replaceAll("_", " ")}`);
      listo();
    } catch (e) { aviso("error", mensajeError(e)); } finally { setEnviando(false); }
  }

  return (
    <Card titulo="Revisar subsanación">
      <ul className="space-y-3">
        {respondidas.map((o) => (
          <li key={o.id} className="rounded-lg border border-slate-200 p-3 text-sm">
            <p className="font-medium">{o.texto}</p>
            {o.respuestas.slice(-1).map((r, i) => <p key={i} className="mt-1 text-slate-600">Respuesta: {r.texto}</p>)}
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {[true, false].map((l) => (
                <button key={String(l)} type="button" onClick={() => setRevs({ ...revs, [o.id]: { ...revs[o.id], levantada: l } })}
                  className={`rounded-md px-3 py-1 text-xs font-medium ${revs[o.id]?.levantada === l ? (l ? "bg-emerald-600 text-white" : "bg-red-600 text-white") : "border border-slate-300"}`}>
                  {l ? "Levantar" : "Reiterar"}
                </button>
              ))}
              <input className={`${inputCls} flex-1`} placeholder="Comentario (opcional)" value={revs[o.id]?.comentario ?? ""}
                onChange={(e) => setRevs({ ...revs, [o.id]: { ...revs[o.id], comentario: e.target.value } })} />
            </div>
          </li>
        ))}
      </ul>
      <Boton className="mt-4" onClick={enviar} cargando={enviando}>Confirmar revisión</Boton>
    </Card>
  );
}

// ------------------------------------------------------------- CUS-13 Decisión
function Decision({ d, listo, aviso }: Props) {
  const compatible = d.evaluacion?.resultado === "COMPATIBLE";
  const [resultado, setResultado] = useState(compatible ? "APROBADA" : "DENEGADA");
  const [sustento, setSustento] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar() {
    setEnviando(true);
    try {
      const r = await api.post<{ numero_licencia?: string }>(`/solicitudes/${d.id_solicitud}/decision`, { resultado, sustento });
      aviso("exito", r.numero_licencia ? `Licencia ${r.numero_licencia} emitida.` : "Resolución emitida.");
      listo();
    } catch (e) { aviso("error", mensajeError(e)); } finally { setEnviando(false); }
  }

  return (
    <Card titulo="Registrar decisión">
      {!compatible && <div className="mb-3"><Alerta tipo="aviso">La compatibilidad de uso es NO COMPATIBLE: corresponde denegar (RN-08).</Alerta></div>}
      <div className="grid gap-4 sm:grid-cols-3">
        <Campo etiqueta="Resultado">
          <select className={inputCls} value={resultado} onChange={(e) => setResultado(e.target.value)}>
            <option value="APROBADA" disabled={!compatible}>APROBADA (emitir licencia)</option>
            <option value="DENEGADA">DENEGADA</option>
            <option value="IMPROCEDENTE">IMPROCEDENTE</option>
          </select>
        </Campo>
        <div className="sm:col-span-2">
          <Campo etiqueta="Sustento (mín. 10 caracteres)"><textarea className={inputCls} rows={3} value={sustento} onChange={(e) => setSustento(e.target.value)} /></Campo>
        </div>
      </div>
      <Boton className="mt-4" variante={resultado === "APROBADA" ? "exito" : "peligro"} onClick={enviar} cargando={enviando} disabled={sustento.trim().length < 10}>
        {resultado === "APROBADA" ? "Aprobar y emitir licencia" : "Registrar resolución"}
      </Boton>
    </Card>
  );
}
