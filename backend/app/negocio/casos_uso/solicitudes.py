"""CUS-04 Presentar solicitud, CUS-05 Cargar documentos y CUS-06 Pagar derecho de trámite."""

import logging
from datetime import date

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.datos import modelos as m
from app.documentos.almacenamiento import BUCKET_POR_TIPO, sanear_nombre, servicio_documentos, validar_archivo
from app.documentos.pdf import DatosDocumento, FabricaPDF
from app.integracion.simulados import pasarela_pago
from app.negocio.casos_uso.comun import (
    ahora,
    calendario,
    cambiar_estado,
    confirmar,
    hoy,
    obtener_solicitud,
    plazo_evaluacion,
    siguiente_correlativo,
)
from app.negocio.dominio.enums import (
    ESTADOS_FINALES,
    CondicionEspecial,
    EstadoRequisito,
    EstadoSolicitud,
    NivelRiesgo,
)
from app.negocio.dominio.errores import ConflictoError, NoEncontradoError, ReglaNegocioError, ValidacionError
from app.negocio.dominio.requisitos import ReglaRequisito, ResolutorRequisitos, condiciones_del_local
from app.negocio.dominio.riesgo import tipo_itse_para
from app.observabilidad.auditoria import registrar_evento
from app.seguridad.auth import UsuarioActual

log = logging.getLogger(__name__)

REQUISITO_GENERADO = "DJ_SOLICITUD"  # lo genera el sistema al aceptar la declaración jurada


def _reglas_procedimiento(db: Session, id_procedimiento: int) -> list[ReglaRequisito]:
    filas = db.execute(
        text(
            """SELECT r.id_requisito, r.codigo, r.descripcion, rp.obligatorio, rp.aplica_tipo_persona::text,
                      rp.aplica_riesgos::text[], rp.condicion_especial::text
               FROM requisito_procedimiento rp JOIN requisito r USING (id_requisito)
               WHERE rp.id_procedimiento = :p ORDER BY r.id_requisito"""
        ),
        {"p": id_procedimiento},
    ).all()
    return [
        ReglaRequisito(f[0], f[1], f[2], f[3], f[4], frozenset(NivelRiesgo(x) for x in f[5]), CondicionEspecial(f[6]))
        for f in filas
    ]


def requisitos_aplicables(db: Session, est: m.Establecimiento, id_procedimiento: int) -> list[ReglaRequisito]:
    resolutor = ResolutorRequisitos(_reglas_procedimiento(db, id_procedimiento))
    condiciones = condiciones_del_local(
        est.es_patrimonio_cultural,
        est.actividad.requiere_autorizacion_sectorial,
        est.actividad.requiere_titulo_profesional,
    )
    return resolutor.resolver(est.solicitante.tipo_persona, est.nivel_riesgo_calculado, condiciones)


def crear_solicitud(
    db: Session,
    usuario: UsuarioActual,
    id_establecimiento: int,
    id_procedimiento: int,
    fecha_fin_vigencia: date | None,
) -> m.Solicitud:
    est = db.get(m.Establecimiento, id_establecimiento)
    if est is None or est.id_solicitante != usuario.id_solicitante:
        raise NoEncontradoError("Establecimiento no encontrado")
    proc = db.get(m.Procedimiento, id_procedimiento)
    if proc is None or not proc.activo:
        raise ValidacionError("Procedimiento no válido")
    if proc.codigo == "LF_TEMPORAL":
        if fecha_fin_vigencia is None or fecha_fin_vigencia <= hoy():
            raise ValidacionError("La licencia temporal requiere una fecha de fin posterior a hoy")
    else:
        fecha_fin_vigencia = None
    # RN-03: ni licencia vigente ni otro trámite en curso para el mismo establecimiento/giro
    en_curso = db.execute(
        select(m.Solicitud.id_solicitud, m.Solicitud.codigo_expediente).where(
            m.Solicitud.id_establecimiento == est.id_establecimiento,
            m.Solicitud.estado.not_in([e.value for e in ESTADOS_FINALES]),
        )
    ).first()
    if en_curso is not None:
        raise ReglaNegocioError(f"El establecimiento ya tiene un trámite en curso {en_curso[1] or '(borrador)'}")
    vigente = db.scalar(
        select(m.Licencia.numero_licencia)
        .join(m.Solicitud, m.Licencia.id_solicitud == m.Solicitud.id_solicitud)
        .where(m.Solicitud.id_establecimiento == est.id_establecimiento, m.Licencia.estado == "VIGENTE")
    )
    if vigente:
        raise ReglaNegocioError(f"El establecimiento ya tiene la licencia vigente {vigente}")

    sol = m.Solicitud(
        id_solicitante=est.id_solicitante,
        id_establecimiento=est.id_establecimiento,
        id_procedimiento=proc.id_procedimiento,
        estado=EstadoSolicitud.BORRADOR,
        fecha_fin_vigencia_solicitada=fecha_fin_vigencia,
    )
    for regla in requisitos_aplicables(db, est, proc.id_procedimiento):
        sol.requisitos.append(m.RequisitoSolicitud(id_requisito=regla.id_requisito, obligatorio=regla.obligatorio))
    db.add(sol)
    confirmar(db)
    registrar_evento(
        sol.id_solicitud, None, "CREACION", usuario.id_usuario, usuario.rol_principal, None, EstadoSolicitud.BORRADOR
    )
    return sol


def eliminar_borrador(db: Session, usuario: UsuarioActual, id_solicitud: int) -> None:
    sol = obtener_solicitud(db, id_solicitud, usuario)
    if sol.estado != EstadoSolicitud.BORRADOR:
        raise ReglaNegocioError("Solo se puede eliminar una solicitud en BORRADOR")
    if sol.pago_confirmado:
        raise ReglaNegocioError("No se puede eliminar un borrador con pago confirmado")
    claves = [(BUCKET_POR_TIPO[d.tipo], d.clave_objeto) for d in sol.documentos]
    # Primero los documentos: su FK a requisito_solicitud no tiene ON DELETE CASCADE
    for d in list(sol.documentos):
        sol.documentos.remove(d)
    db.flush()
    db.delete(sol)
    confirmar(db)
    for bucket, clave in claves:
        try:
            servicio_documentos.eliminar(bucket, clave)
        except Exception:
            log.warning("No se pudo borrar el objeto %s", clave)


def cargar_documento(
    db: Session,
    usuario: UsuarioActual,
    id_solicitud: int,
    contenido: bytes,
    nombre: str | None,
    id_req_solicitud: int | None,
) -> m.Documento:
    sol = obtener_solicitud(db, id_solicitud, usuario)
    if sol.estado not in (EstadoSolicitud.BORRADOR, EstadoSolicitud.OBSERVADO):
        raise ReglaNegocioError("Solo se pueden adjuntar documentos en BORRADOR u OBSERVADO")
    req: m.RequisitoSolicitud | None = None
    if id_req_solicitud is not None:
        req = next((r for r in sol.requisitos if r.id_req_solicitud == id_req_solicitud), None)
        if req is None:
            raise NoEncontradoError("El requisito no pertenece a esta solicitud")
        if req.requisito.codigo == REQUISITO_GENERADO:
            raise ValidacionError("Este requisito lo genera el sistema al aceptar la declaración jurada")
    elif sol.estado == EstadoSolicitud.BORRADOR:
        raise ValidacionError("Indique el requisito al que corresponde el documento")

    archivo = validar_archivo(contenido)
    tipo = "REQUISITO" if sol.estado == EstadoSolicitud.BORRADOR else "SUBSANACION"
    prefijo = sol.codigo_expediente or f"borrador-{sol.id_solicitud}"
    clave = servicio_documentos.nueva_clave(prefijo, tipo, archivo.extension)
    bucket = BUCKET_POR_TIPO[tipo]
    servicio_documentos.guardar(bucket, clave, archivo.contenido, archivo.tipo_mime)
    doc = m.Documento(
        id_solicitud=sol.id_solicitud,
        id_req_solicitud=req.id_req_solicitud if req else None,
        tipo=tipo,
        nombre_original=sanear_nombre(nombre),
        clave_objeto=clave,
        tipo_mime=archivo.tipo_mime,
        tamano_bytes=archivo.tamano,
        sha256=archivo.sha256,
        subido_por=usuario.id_usuario,
    )
    db.add(doc)
    if req is not None and sol.estado == EstadoSolicitud.BORRADOR:
        req.estado = EstadoRequisito.ADJUNTADO
    try:
        confirmar(db)
    except Exception:
        servicio_documentos.eliminar(bucket, clave)  # compensación: no dejar objetos huérfanos
        raise
    return doc


def pagar(db: Session, usuario: UsuarioActual, id_solicitud: int, numero_tarjeta: str) -> m.Pago:
    sol = obtener_solicitud(db, id_solicitud, usuario)
    if sol.estado != EstadoSolicitud.BORRADOR:
        raise ReglaNegocioError("Solo se paga una solicitud en BORRADOR")
    if sol.pago_confirmado:
        raise ConflictoError("El derecho de trámite ya fue pagado")
    monto = sol.procedimiento.costo_derecho
    resultado = pasarela_pago.cobrar(monto, numero_tarjeta, f"SOL-{sol.id_solicitud}")
    pago = m.Pago(
        id_solicitud=sol.id_solicitud,
        monto=monto,
        codigo_operacion=resultado.codigo_operacion,
        estado="CONFIRMADO" if resultado.aprobado else "RECHAZADO",
    )
    sol.pagos.append(pago)
    confirmar(db)
    registrar_evento(
        sol.id_solicitud,
        None,
        "PAGO",
        usuario.id_usuario,
        usuario.rol_principal,
        detalle={"estado": pago.estado, "monto": str(monto), "mensaje": resultado.mensaje},
    )
    if not resultado.aprobado:
        raise ValidacionError(resultado.mensaje)
    return pago


def emitir_pdf(
    db: Session, sol: m.Solicitud, tipo: str, numero: str, datos: DatosDocumento, id_usuario: int
) -> m.Documento:
    """Genera el PDF, lo sube al bucket `emitidos` y registra el DOCUMENTO (sin commit)."""
    contenido = FabricaPDF.crear(tipo).generar(datos)
    clave = f"{sol.codigo_expediente}/{tipo}-{numero}.pdf"
    servicio_documentos.guardar("emitidos", clave, contenido, "application/pdf")
    validado = validar_archivo(contenido)
    doc = m.Documento(
        id_solicitud=sol.id_solicitud,
        tipo=tipo,
        nombre_original=f"{tipo}-{numero}.pdf",
        clave_objeto=clave,
        tipo_mime="application/pdf",
        tamano_bytes=validado.tamano,
        sha256=validado.sha256,
        subido_por=id_usuario,
    )
    db.add(doc)
    db.flush()
    return doc


def presentar(db: Session, usuario: UsuarioActual, id_solicitud: int, acepta_declaracion: bool) -> m.Solicitud:
    sol = obtener_solicitud(db, id_solicitud, usuario)
    if sol.estado != EstadoSolicitud.BORRADOR:
        raise ReglaNegocioError("La solicitud ya fue presentada")
    if not acepta_declaracion:
        raise ValidacionError("Debe aceptar la declaración jurada")
    faltantes = [
        r.requisito.descripcion
        for r in sol.requisitos
        if r.obligatorio and r.requisito.codigo != REQUISITO_GENERADO and r.estado == EstadoRequisito.PENDIENTE
    ]
    if faltantes:
        raise ReglaNegocioError("Faltan requisitos obligatorios", {"faltantes": faltantes})
    if not sol.pago_confirmado:
        raise ReglaNegocioError("Falta el pago confirmado del derecho de trámite (RN-05)")

    for r in sol.requisitos:
        if r.requisito.codigo == REQUISITO_GENERADO:
            r.estado = EstadoRequisito.ADJUNTADO
    nivel = NivelRiesgo(sol.establecimiento.nivel_riesgo_calculado)
    sol.codigo_expediente = siguiente_correlativo(db, "seq_expediente", "LF")
    sol.nivel_riesgo = nivel
    sol.tipo_itse = tipo_itse_para(nivel)
    sol.fecha_presentacion = ahora()
    sol.fecha_limite_evaluacion = calendario(db).sumar_dias_habiles(hoy(), plazo_evaluacion(db, nivel))
    evento = cambiar_estado(sol, EstadoSolicitud.PRESENTADO, usuario, {"codigo": sol.codigo_expediente})

    est = sol.establecimiento
    datos = DatosDocumento(
        titulo="CARGO DE RECEPCIÓN DE SOLICITUD",
        numero=sol.codigo_expediente,
        fecha=sol.fecha_presentacion,
        filas=[
            ("Expediente", sol.codigo_expediente),
            ("Procedimiento", sol.procedimiento.nombre),
            ("Solicitante", f"{sol.solicitante.nombre_mostrar} ({sol.solicitante.numero_documento})"),
            ("Establecimiento", est.nombre_comercial),
            ("Dirección", est.direccion),
            ("Giro", f"{est.actividad.codigo_ciiu} - {est.actividad.descripcion}"),
            ("Nivel de riesgo", f"{nivel} (ITSE {sol.tipo_itse.lower()})"),
            ("Derecho pagado", f"S/ {sol.procedimiento.costo_derecho:.2f}"),
            ("Fecha límite de evaluación", sol.fecha_limite_evaluacion.strftime("%d/%m/%Y")),
        ],
        parrafos=[
            "El solicitante declara bajo juramento que la información y los documentos presentados son veraces "
            "(declaración jurada aceptada electrónicamente)."
        ],
    )
    emitir_pdf(db, sol, "CARGO", sol.codigo_expediente, datos, usuario.id_usuario)
    confirmar(db, evento)
    return sol


def mis_solicitudes(db: Session, usuario: UsuarioActual) -> list[m.Solicitud]:
    return list(
        db.scalars(
            select(m.Solicitud)
            .where(m.Solicitud.id_solicitante == usuario.id_solicitante)
            .order_by(m.Solicitud.id_solicitud.desc())
        )
        .unique()
        .all()
    )
