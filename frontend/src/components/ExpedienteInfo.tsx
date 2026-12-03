import { api } from "../api";
import type { Detalle, DocumentoInfo } from "../tipos";
import { Card, Dato, Insignia, fecha } from "./ui";

export function BotonDocumento({ doc }: { doc: DocumentoInfo }) {
  return (
    <button
      type="button"
      onClick={() => api.abrirDocumento(doc.id_documento)}
      className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-blue-800 hover:bg-blue-50"
      title={`SHA-256: ${doc.sha256}`}
    >
      📄 {doc.nombre}
    </button>
  );
}

export function Encabezado({ d }: { d: Detalle }) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div>
        <p className="text-sm text-slate-500">{d.procedimiento}</p>
        <h1 className="text-2xl font-semibold text-slate-900">{d.codigo_expediente ?? `Borrador #${d.id_solicitud}`}</h1>
        <p className="text-sm text-slate-600">{d.establecimiento} · {d.solicitante}</p>
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <Insignia valor={d.estado} texto={d.estado_etiqueta} />
        <Insignia valor={d.nivel_riesgo} texto={`Riesgo ${d.nivel_riesgo?.replace("_", " ")}`} />
        {d.tipo_itse && <Insignia valor="REALIZADA" texto={`ITSE ${d.tipo_itse.toLowerCase()}`} />}
        {d.silencio_positivo_aplicable && <Insignia valor="OBSERVADO" texto="Silencio positivo" />}
      </div>
    </div>
  );
}

export function DatosGenerales({ d }: { d: Detalle }) {
  const e = d.establecimiento_detalle;
  const s = d.solicitante_detalle;
  return (
    <Card titulo="Datos del expediente">
      <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Dato etiqueta="Solicitante">{s.nombre}</Dato>
        <Dato etiqueta={s.tipo_documento}>{s.numero_documento}</Dato>
        <Dato etiqueta="Correo">{s.correo}</Dato>
        <Dato etiqueta="Presentado">{fecha(d.fecha_presentacion, true)}</Dato>
        <Dato etiqueta="Establecimiento">{e.nombre_comercial}</Dato>
        <Dato etiqueta="Dirección">{e.direccion}</Dato>
        <Dato etiqueta="Zona">{e.zona}</Dato>
        <Dato etiqueta="Giro">{e.giro}</Dato>
        <Dato etiqueta="Área / aforo / pisos">{`${e.area_m2} m² · ${e.aforo} pers. · ${e.numero_pisos} piso(s)`}</Dato>
        <Dato etiqueta="Condiciones">
          {[e.tiene_sotano && "Sótano", e.es_patrimonio_cultural && "Patrimonio cultural"].filter(Boolean).join(", ") || "Ninguna"}
        </Dato>
        <Dato etiqueta="Fecha límite de evaluación">{fecha(d.fecha_limite_evaluacion)}</Dato>
        <Dato etiqueta="Días suspendidos">{d.dias_suspendidos}</Dato>
      </dl>
      {s.representantes.length > 0 && (
        <div className="mt-4 border-t border-slate-100 pt-4">
          <p className="mb-2 text-xs uppercase tracking-wide text-slate-500">Representantes</p>
          {s.representantes.map((r) => (
            <p key={r.dni} className="text-sm">
              {r.nombre} (DNI {r.dni}) · {r.cargo} · Partida {r.partida_registral} · Poder al {fecha(r.fecha_vigencia_poder)}{" "}
              {r.poder_vencido && <Insignia valor="DESFAVORABLE" texto="Vigencia de poder > 30 días" />}
            </p>
          ))}
        </div>
      )}
    </Card>
  );
}

export function Resultados({ d }: { d: Detalle }) {
  if (!d.evaluacion && !d.inspecciones.length && !d.decision && !d.documentos_emitidos.length) return null;
  return (
    <Card titulo="Evaluación, inspección y resolución">
      <div className="space-y-4 text-sm">
        {d.evaluacion && (
          <div>
            <p className="font-medium">Zonificación: <Insignia valor={d.evaluacion.resultado === "COMPATIBLE" ? "FAVORABLE" : "DESFAVORABLE"} texto={d.evaluacion.resultado} /></p>
            <p className="text-slate-600">{d.evaluacion.sustento}</p>
            {d.evaluacion.nivel_riesgo_reclasificado && <p className="text-slate-600">Riesgo reclasificado a {d.evaluacion.nivel_riesgo_reclasificado}</p>}
          </div>
        )}
        {d.inspecciones.map((i) => (
          <div key={i.id_inspeccion}>
            <p className="font-medium">
              ITSE {i.tipo.toLowerCase()} · {i.inspector} · {fecha(i.fecha_programada, true)} <Insignia valor={i.estado} />{" "}
              <Insignia valor={i.resultado} />
            </p>
          </div>
        ))}
        {d.fotos_inspeccion.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs text-slate-500">Evidencias de inspección:</span>
            {d.fotos_inspeccion.map((doc) => <BotonDocumento key={doc.id_documento} doc={doc} />)}
          </div>
        )}
        {d.decision && (
          <div>
            <p className="font-medium">Decisión: <Insignia valor={d.decision.resultado === "APROBADA" ? "FAVORABLE" : "DESFAVORABLE"} texto={d.decision.resultado} /></p>
            <p className="text-slate-600">{d.decision.sustento}</p>
          </div>
        )}
        {d.licencia && (
          <p>
            Licencia <strong>{d.licencia.numero_licencia}</strong> <Insignia valor={d.licencia.estado} /> ·{" "}
            <a className="text-blue-800 hover:underline" href={`/verificar/${d.licencia.codigo_verificacion}`} target="_blank" rel="noreferrer">verificar</a>
          </p>
        )}
        {d.documentos_emitidos.length > 0 && (
          <div className="flex flex-wrap gap-2">{d.documentos_emitidos.map((doc) => <BotonDocumento key={doc.id_documento} doc={doc} />)}</div>
        )}
      </div>
    </Card>
  );
}

export function ListaObservaciones({ d }: { d: Detalle }) {
  if (!d.observaciones.length) return null;
  return (
    <Card titulo="Observaciones">
      <ul className="space-y-3">
        {d.observaciones.map((o) => (
          <li key={o.id} className="rounded-lg border border-slate-200 p-3 text-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-medium">{o.etapa}{o.codigo_requisito && ` · ${o.codigo_requisito}`}</span>
              <span className="flex items-center gap-2 text-xs text-slate-500">Plazo {fecha(o.plazo_limite)} <Insignia valor={o.estado} /></span>
            </div>
            <p className="mt-1 text-slate-700">{o.texto}</p>
            {o.respuestas.map((r, i) => (
              <p key={i} className="mt-2 border-l-2 border-blue-300 pl-3 text-slate-600">
                <span className="text-xs text-slate-400">{fecha(r.fecha, true)} · respuesta:</span> {r.texto}
                {r.ids_documento.length > 0 && ` (${r.ids_documento.length} documento(s))`}
              </p>
            ))}
            {o.revision?.comentario && <p className="mt-2 text-xs text-slate-500">Revisión: {o.revision.comentario}</p>}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function LineaTiempo({ d }: { d: Detalle }) {
  return (
    <Card titulo="Línea de tiempo">
      <ol className="relative space-y-4 border-l border-slate-200 pl-5">
        {d.eventos.map((ev) => (
          <li key={ev.id} className="text-sm">
            <span className="absolute -left-1.5 mt-1.5 h-3 w-3 rounded-full border-2 border-white bg-blue-800" />
            <p className="text-xs text-slate-500">{fecha(ev.fecha, true)} · {ev.rol ?? "SISTEMA"}</p>
            <p className="font-medium text-slate-800">
              {ev.tipo === "CAMBIO_ESTADO" ? (
                <>{ev.estado_anterior?.replaceAll("_", " ")} → {ev.estado_nuevo?.replaceAll("_", " ")}</>
              ) : ev.tipo.replaceAll("_", " ").toLowerCase().replace(/^./, (c) => c.toUpperCase())}
            </p>
            {ev.detalle && Object.keys(ev.detalle).length > 0 && (
              <p className="text-xs text-slate-500">
                {Object.entries(ev.detalle).map(([k, v]) => `${k}: ${String(v)}`).join(" · ")}
              </p>
            )}
          </li>
        ))}
        {!d.eventos.length && <li className="text-sm text-slate-500">Sin eventos</li>}
      </ol>
    </Card>
  );
}
