"""CUS-07 Verificar requisitos, CUS-08 Evaluar zonificación, CUS-09/10 Inspección, CUS-13/14 Decisión."""

import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.datos import modelos as m
from app.datos.mongo import get_mongo
from app.documentos.almacenamiento import sanear_nombre, servicio_documentos, validar_archivo
from app.documentos.pdf import DatosDocumento
from app.integracion.simulados import notificador
from app.negocio.casos_uso.comun import (
    ahora,
    cambiar_estado,
    confirmar,
    obtener_solicitud,
    siguiente_correlativo,
)
from app.negocio.casos_uso.observaciones import NuevaObservacion, observar
from app.negocio.casos_uso.solicitudes import emitir_pdf
from app.negocio.dominio.enums import (
    EstadoRequisito,
    EstadoSolicitud,
    Etapa,
    NivelRiesgo,
    ResultadoDecision,
    ResultadoInspeccion,
    ResultadoZonificacion,
    Rol,
    TipoItse,
)
from app.negocio.dominio.errores import (
    ConflictoError,
    NoEncontradoError,
    ProhibidoError,
    ReglaNegocioError,
    ValidacionError,
)
from app.negocio.dominio.riesgo import tipo_itse_para
from app.observabilidad.auditoria import registrar_evento
from app.seguridad.auth import UsuarioActual

# ---------------------------------------------------------------- CUS-07 Verificar requisitos


@dataclass
class MarcaRequisito:
    id_req_solicitud: int
    conforme: bool
    comentario: str | None = None


def verificar_requisitos(db: Session, usuario: UsuarioActual, id_solicitud: int, marcas: list[MarcaRequisito]) -> str:
    sol = obtener_solicitud(db, id_solicitud)
    if sol.estado != EstadoSolicitud.PRESENTADO:
        raise ReglaNegocioError("Solo se verifican expedientes PRESENTADOS")
    por_id = {mk.id_req_solicitud: mk for mk in marcas}
    faltan = [
        r.requisito.codigo
        for r in sol.requisitos
        if r.id_req_solicitud not in por_id and (r.obligatorio or r.estado != EstadoRequisito.PENDIENTE)
    ]
    if faltan:
        raise ValidacionError("Marque todos los requisitos presentados", {"faltan": faltan})

    observaciones: list[NuevaObservacion] = []
    for r in sol.requisitos:
        mk = por_id.get(r.id_req_solicitud)
        if mk is None:
            continue
        r.estado = EstadoRequisito.CONFORME if mk.conforme else EstadoRequisito.OBSERVADO
        r.comentario_verificacion = mk.comentario
        if not mk.conforme:
            if not mk.comentario or len(mk.comentario.strip()) < 5:
                raise ValidacionError(f"Explique la observación del requisito {r.requisito.codigo}")
            observaciones.append(NuevaObservacion(mk.comentario, r.requisito.codigo))

    if observaciones:
        evento, docs = observar(db, sol, Etapa.VERIFICACION, observaciones, usuario)
        confirmar(db, evento)
        get_mongo().observaciones.insert_many(docs)
    else:
        confirmar(db, cambiar_estado(sol, EstadoSolicitud.EN_EVALUACION, usuario))
    return sol.estado


# ---------------------------------------------------------------- CUS-08 Evaluar zonificación


def sugerencia_zonificacion(db: Session, id_solicitud: int) -> dict[str, Any]:
    sol = obtener_solicitud(db, id_solicitud)
    est = sol.establecimiento
    comp = db.get(m.CompatibilidadUso, (est.id_zona, est.id_actividad))
    if comp is None:
        resultado = ResultadoZonificacion.NO_REGISTRADO
    else:
        resultado = ResultadoZonificacion.COMPATIBLE if comp.compatible else ResultadoZonificacion.NO_COMPATIBLE
    return {
        "resultado_sugerido": resultado,
        "zona": {"codigo": est.zona.codigo, "descripcion": est.zona.descripcion},
        "giro": {"codigo": est.actividad.codigo_ciiu, "descripcion": est.actividad.descripcion},
        "nivel_riesgo": sol.nivel_riesgo,
        "observacion": comp.observacion if comp else "La combinación zona-giro no figura en la tabla",
    }


def evaluar_zonificacion(
    db: Session,
    usuario: UsuarioActual,
    id_solicitud: int,
    resultado: ResultadoZonificacion,
    sustento: str,
    nivel_reclasificado: NivelRiesgo | None,
) -> str:
    sol = obtener_solicitud(db, id_solicitud)
    if sol.estado != EstadoSolicitud.EN_EVALUACION:
        raise ReglaNegocioError("El expediente no está EN_EVALUACION")
    if resultado == ResultadoZonificacion.NO_REGISTRADO:
        raise ValidacionError("Decida COMPATIBLE o NO_COMPATIBLE con sustento")
    if len(sustento.strip()) < 10:
        raise ValidacionError("El sustento debe tener al menos 10 caracteres")

    if nivel_reclasificado and nivel_reclasificado != sol.nivel_riesgo:
        registrar_evento(
            sol.id_solicitud,
            sol.codigo_expediente,
            "RECLASIFICACION_RIESGO",
            usuario.id_usuario,
            usuario.rol_principal,
            detalle={"de": sol.nivel_riesgo, "a": nivel_reclasificado, "sustento": sustento},
        )
        sol.nivel_riesgo = nivel_reclasificado
        sol.tipo_itse = tipo_itse_para(nivel_reclasificado)

    ev = sol.evaluacion or m.EvaluacionZonificacion(id_solicitud=sol.id_solicitud, id_zona=sol.establecimiento.id_zona)
    ev.resultado = resultado
    ev.sustento = sustento.strip()
    ev.nivel_riesgo_reclasificado = nivel_reclasificado
    ev.id_evaluador = usuario.id_usuario
    ev.fecha = ahora()
    db.add(ev)

    if resultado == ResultadoZonificacion.COMPATIBLE and sol.tipo_itse == TipoItse.PREVIA:
        destino = EstadoSolicitud.EN_INSPECCION
    else:
        destino = EstadoSolicitud.PENDIENTE_DECISION
    confirmar(db, cambiar_estado(sol, destino, usuario, {"zonificacion": resultado}))
    return sol.estado


# ---------------------------------------------------------------- CUS-09 Programar inspección


def _inspeccion_activa(sol: m.Solicitud, tipo: str) -> m.Inspeccion | None:
    return next((i for i in sol.inspecciones if i.tipo == tipo and i.estado == "PROGRAMADA"), None)


def programar_inspeccion(
    db: Session, usuario: UsuarioActual, id_solicitud: int, id_inspector: int, fecha: datetime
) -> m.Inspeccion:
    sol = obtener_solicitud(db, id_solicitud)
    if sol.estado == EstadoSolicitud.EN_INSPECCION:
        tipo = TipoItse.PREVIA
    elif sol.estado == EstadoSolicitud.LICENCIA_EMITIDA and sol.tipo_itse == TipoItse.POSTERIOR:
        tipo = TipoItse.POSTERIOR
        if any(i.tipo == TipoItse.POSTERIOR and i.estado != "CANCELADA" for i in sol.inspecciones):
            raise ReglaNegocioError("La ITSE posterior ya fue programada")
    else:
        raise ReglaNegocioError("El expediente no requiere programar una inspección")
    if _inspeccion_activa(sol, tipo):
        raise ReglaNegocioError("Ya hay una inspección programada para este expediente")
    inspector = db.get(m.Usuario, id_inspector)
    if inspector is None or Rol.INSPECTOR not in inspector.codigos_rol or not inspector.activo:
        raise ValidacionError("El usuario elegido no es un inspector activo")
    if fecha.tzinfo is None:
        raise ValidacionError("La fecha debe incluir zona horaria")
    if fecha <= ahora():
        raise ValidacionError("La fecha programada no puede ser pasada")
    insp = m.Inspeccion(
        id_solicitud=sol.id_solicitud, tipo=tipo, id_inspector=id_inspector, fecha_programada=fecha, estado="PROGRAMADA"
    )
    db.add(insp)
    try:
        confirmar(db)
    except ConflictoError as exc:
        raise ConflictoError("El inspector ya tiene una inspección en ese horario") from exc
    registrar_evento(
        sol.id_solicitud,
        sol.codigo_expediente,
        "INSPECCION_PROGRAMADA",
        usuario.id_usuario,
        usuario.rol_principal,
        detalle={"tipo": tipo, "inspector": inspector.nombres, "fecha": fecha.isoformat()},
    )
    texto = f"Inspección {tipo} del expediente {sol.codigo_expediente} programada para el {fecha:%d/%m/%Y %H:%M}."
    notificador.notificar(sol.solicitante.correo, "Inspección programada", texto, sol.id_solicitud)
    notificador.notificar(inspector.correo, "Nueva inspección asignada", texto, sol.id_solicitud)
    return insp


# ---------------------------------------------------------------- CUS-10 Registrar inspección


def _obtener_inspeccion(db: Session, usuario: UsuarioActual, id_inspeccion: int) -> m.Inspeccion:
    insp = db.get(m.Inspeccion, id_inspeccion)
    if insp is None:
        raise NoEncontradoError("Inspección no encontrada")
    if insp.id_inspector != usuario.id_usuario:
        raise ProhibidoError("La inspección está asignada a otro inspector")
    return insp


def plantilla_inspeccion(db: Session, usuario: UsuarioActual, id_inspeccion: int) -> dict[str, Any]:
    insp = _obtener_inspeccion(db, usuario, id_inspeccion)
    sol = obtener_solicitud(db, insp.id_solicitud)
    col = get_mongo().plantillas_inspeccion
    nivel = sol.nivel_riesgo
    plantilla = col.find_one(
        {"codigo_ciiu": sol.establecimiento.actividad.codigo_ciiu, "nivel_riesgo": nivel}
    ) or col.find_one({"codigo_ciiu": "*", "nivel_riesgo": nivel})
    if plantilla is None:
        raise NoEncontradoError("No hay plantilla de inspección configurada")
    return {"nombre": plantilla["nombre"], "items": plantilla["items"], "tipo": insp.tipo}


@dataclass
class ItemInspeccion:
    codigo: str
    pregunta: str
    respuesta: str  # CUMPLE | NO_CUMPLE | NO_APLICA
    comentario: str | None = None
    ids_foto: list[int] = field(default_factory=list)


def subir_foto_inspeccion(
    db: Session, usuario: UsuarioActual, id_inspeccion: int, contenido: bytes, nombre: str | None
) -> m.Documento:
    """Evidencia fotográfica de la inspección (CUS-10 paso 2, include CUS-05). Bucket `inspecciones`."""
    insp = _obtener_inspeccion(db, usuario, id_inspeccion)
    if insp.estado != "PROGRAMADA":
        raise ReglaNegocioError("La inspección ya fue registrada")
    archivo = validar_archivo(contenido)
    if not archivo.tipo_mime.startswith("image/"):
        raise ValidacionError("Las evidencias deben ser fotos JPG o PNG")
    sol = obtener_solicitud(db, insp.id_solicitud)
    clave = f"{sol.codigo_expediente}/insp-{insp.id_inspeccion}/{uuid.uuid4().hex}.{archivo.extension}"
    servicio_documentos.guardar("inspecciones", clave, archivo.contenido, archivo.tipo_mime)
    doc = m.Documento(
        id_solicitud=sol.id_solicitud,
        tipo="FOTO_INSPECCION",
        nombre_original=sanear_nombre(nombre),
        clave_objeto=clave,
        tipo_mime=archivo.tipo_mime,
        tamano_bytes=archivo.tamano,
        sha256=archivo.sha256,
        subido_por=usuario.id_usuario,
    )
    db.add(doc)
    try:
        confirmar(db)
    except Exception:
        servicio_documentos.eliminar("inspecciones", clave)
        raise
    return doc


def registrar_inspeccion(
    db: Session,
    usuario: UsuarioActual,
    id_inspeccion: int,
    items: list[ItemInspeccion],
    resultado: ResultadoInspeccion,
    observaciones: list[str],
) -> str:
    insp = _obtener_inspeccion(db, usuario, id_inspeccion)
    if insp.estado != "PROGRAMADA":
        raise ReglaNegocioError("La inspección ya fue registrada o cancelada")
    sol = obtener_solicitud(db, insp.id_solicitud)
    if not items:
        raise ValidacionError("Responda el checklist")
    if any(i.respuesta not in ("CUMPLE", "NO_CUMPLE", "NO_APLICA") for i in items):
        raise ValidacionError("Respuesta de checklist inválida")
    previa = insp.tipo == TipoItse.PREVIA
    if previa and sol.estado != EstadoSolicitud.EN_INSPECCION:
        raise ReglaNegocioError("El expediente no está EN_INSPECCION")
    if previa and resultado == ResultadoInspeccion.DESFAVORABLE and not observaciones:
        raise ValidacionError("Un resultado DESFAVORABLE requiere observaciones para el solicitante")
    fotos_validas = {d.id_documento for d in sol.documentos if d.tipo == "FOTO_INSPECCION"}
    if any(not set(i.ids_foto) <= fotos_validas for i in items):
        raise ValidacionError("Alguna foto no pertenece a este expediente")

    formulario = get_mongo().formularios_inspeccion.insert_one(
        {
            "id_inspeccion": insp.id_inspeccion,
            "id_solicitud": sol.id_solicitud,
            "tipo": insp.tipo,
            "items": [i.__dict__ for i in items],
            "resultado": resultado.value,
            "creado_en": ahora(),
        }
    )
    insp.estado = "REALIZADA"
    insp.resultado = resultado
    insp.fecha_realizada = ahora()
    insp.id_formulario = str(formulario.inserted_id)

    if not previa:
        confirmar(db)
        registrar_evento(
            sol.id_solicitud,
            sol.codigo_expediente,
            "ITSE_POSTERIOR",
            usuario.id_usuario,
            usuario.rol_principal,
            detalle={"resultado": resultado},
        )
        if resultado == ResultadoInspeccion.DESFAVORABLE:  # RN-09: alerta al jefe, la licencia no cambia
            notificador.notificar(
                "jefe@simulif.pe",
                f"ALERTA: ITSE posterior desfavorable {sol.codigo_expediente}",
                "Inicie las acciones de fiscalización correspondientes.",
                sol.id_solicitud,
            )
        return sol.estado

    if resultado == ResultadoInspeccion.FAVORABLE:
        confirmar(db, cambiar_estado(sol, EstadoSolicitud.PENDIENTE_DECISION, usuario, {"itse": "FAVORABLE"}))
    else:
        evento, docs = observar(db, sol, Etapa.INSPECCION, [NuevaObservacion(t) for t in observaciones], usuario)
        confirmar(db, evento)
        get_mongo().observaciones.insert_many(docs)
    return sol.estado


# ---------------------------------------------------------------- CUS-13/14 Decisión y emisión


def decidir(
    db: Session, usuario: UsuarioActual, id_solicitud: int, resultado: ResultadoDecision, sustento: str
) -> dict[str, Any]:
    sol = obtener_solicitud(db, id_solicitud)
    if sol.estado != EstadoSolicitud.PENDIENTE_DECISION:
        raise ReglaNegocioError("El expediente no está PENDIENTE_DECISION")
    if any(i.id_inspector == usuario.id_usuario for i in sol.inspecciones):
        raise ProhibidoError("Quien inspeccionó el expediente no puede decidirlo (RN-15)")
    if len(sustento.strip()) < 10:
        raise ValidacionError("El sustento debe tener al menos 10 caracteres")
    if resultado == ResultadoDecision.APROBADA:
        if sol.evaluacion is None or sol.evaluacion.resultado != ResultadoZonificacion.COMPATIBLE:
            raise ReglaNegocioError("No se puede aprobar sin compatibilidad de uso COMPATIBLE (RN-08)")
        if sol.tipo_itse == TipoItse.PREVIA and not any(
            i.tipo == TipoItse.PREVIA and i.resultado == ResultadoInspeccion.FAVORABLE for i in sol.inspecciones
        ):
            raise ReglaNegocioError("No se puede aprobar sin ITSE previa FAVORABLE (RN-08)")

    est = sol.establecimiento
    filas = [
        ("Expediente", sol.codigo_expediente or ""),
        ("Titular", f"{sol.solicitante.nombre_mostrar} ({sol.solicitante.numero_documento})"),
        ("Establecimiento", est.nombre_comercial),
        ("Dirección", est.direccion),
        ("Giro", f"{est.actividad.codigo_ciiu} - {est.actividad.descripcion}"),
        ("Área / aforo", f"{est.area_m2} m² / {est.aforo} personas"),
        ("Nivel de riesgo", str(sol.nivel_riesgo)),
    ]
    decision = m.Decision(
        id_solicitud=sol.id_solicitud, resultado=resultado, sustento=sustento.strip(), id_usuario=usuario.id_usuario
    )
    respuesta: dict[str, Any] = {"resultado": resultado}

    if resultado == ResultadoDecision.APROBADA:
        numero = siguiente_correlativo(db, "seq_licencia", "LIC")
        codigo = secrets.token_hex(16)
        temporal = sol.procedimiento.codigo == "LF_TEMPORAL"
        fin = sol.fecha_fin_vigencia_solicitada if temporal else None
        url = f"{get_settings().app_base_url.rstrip('/')}/verificar/{codigo}"
        datos = DatosDocumento(
            titulo="LICENCIA DE FUNCIONAMIENTO",
            numero=numero,
            fecha=ahora(),
            filas=filas
            + [
                ("Vigencia", f"Temporal hasta {fin:%d/%m/%Y}" if fin else "Indeterminada"),
                ("Código de verificación", codigo),
            ],
            parrafos=[
                "Se otorga la presente licencia conforme a la Ley N.° 28976, Ley Marco de Licencia de "
                "Funcionamiento. Debe exhibirse en un lugar visible del establecimiento."
            ],
            url_qr=url,
        )
        doc = emitir_pdf(db, sol, "LICENCIA", numero, datos, usuario.id_usuario)
        db.add(
            m.Licencia(
                numero_licencia=numero,
                id_solicitud=sol.id_solicitud,
                tipo_vigencia="TEMPORAL" if fin else "INDETERMINADA",
                fecha_fin_vigencia=fin,
                estado="VIGENTE",
                codigo_verificacion=codigo,
                id_documento_pdf=doc.id_documento,
            )
        )
        destino = EstadoSolicitud.LICENCIA_EMITIDA
        respuesta.update(numero_licencia=numero, codigo_verificacion=codigo, url_verificacion=url)
    else:
        numero = f"RES-{ahora().year}-{sol.id_solicitud:06d}"
        datos = DatosDocumento(
            titulo="RESOLUCIÓN DE " + ("DENEGATORIA" if resultado == ResultadoDecision.DENEGADA else "IMPROCEDENCIA"),
            numero=numero,
            fecha=ahora(),
            filas=filas,
            parrafos=["Sustento: " + sustento.strip()],
        )
        doc = emitir_pdf(db, sol, "RESOLUCION", numero, datos, usuario.id_usuario)
        decision.id_documento_resolucion = doc.id_documento
        destino = EstadoSolicitud.DENEGADO if resultado == ResultadoDecision.DENEGADA else EstadoSolicitud.IMPROCEDENTE
    db.add(decision)
    confirmar(db, cambiar_estado(sol, destino, usuario, {"decision": resultado}))
    return respuesta


# ---------------------------------------------------------------- CUS-17 Bandeja


def bandeja(db: Session, usuario: UsuarioActual, estado: str | None, riesgo: str | None) -> list[m.Solicitud]:
    S = m.Solicitud
    condiciones = []
    if usuario.tiene(Rol.ADMIN):
        condiciones.append(S.estado != EstadoSolicitud.BORRADOR)
    if usuario.tiene(Rol.MESA_PARTES):
        condiciones.append(S.estado == EstadoSolicitud.PRESENTADO)
        condiciones.append((S.estado == EstadoSolicitud.SUBSANADO) & (S.etapa_observada == Etapa.VERIFICACION))
    if usuario.tiene(Rol.EVALUADOR):
        condiciones.append(S.estado == EstadoSolicitud.EN_EVALUACION)
        condiciones.append((S.estado == EstadoSolicitud.SUBSANADO) & (S.etapa_observada == Etapa.EVALUACION))
    if usuario.tiene(Rol.INSPECTOR):
        mias = select(m.Inspeccion.id_solicitud).where(m.Inspeccion.id_inspector == usuario.id_usuario)
        programadas = mias.where(m.Inspeccion.estado == "PROGRAMADA")
        condiciones.append(S.id_solicitud.in_(programadas))
        condiciones.append(
            (S.estado == EstadoSolicitud.SUBSANADO) & (S.etapa_observada == Etapa.INSPECCION) & S.id_solicitud.in_(mias)
        )
    if usuario.tiene(Rol.JEFE):
        programadas_todas = select(m.Inspeccion.id_solicitud).where(m.Inspeccion.estado == "PROGRAMADA")
        con_posterior = select(m.Inspeccion.id_solicitud).where(
            m.Inspeccion.tipo == "POSTERIOR", m.Inspeccion.estado != "CANCELADA"
        )
        condiciones.append((S.estado == EstadoSolicitud.EN_INSPECCION) & S.id_solicitud.not_in(programadas_todas))
        condiciones.append(S.estado == EstadoSolicitud.PENDIENTE_DECISION)
        condiciones.append(
            (S.estado == EstadoSolicitud.LICENCIA_EMITIDA)
            & (S.tipo_itse == TipoItse.POSTERIOR)
            & S.id_solicitud.not_in(con_posterior)
        )
    if not condiciones:
        return []
    consulta = select(S).where(or_(*condiciones))
    if estado:
        consulta = consulta.where(S.estado == estado)
    if riesgo:
        consulta = consulta.where(S.nivel_riesgo == riesgo)
    consulta = consulta.order_by(S.fecha_limite_evaluacion.asc().nulls_last(), S.id_solicitud)
    return list(db.scalars(consulta).unique().all())
