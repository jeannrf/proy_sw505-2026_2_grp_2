"""CUS-15 Mis expedientes, CUS-16 Consulta pública, CUS-19 Auditoría e indicadores."""

from datetime import date, datetime
from typing import Any

from bson import ObjectId
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.datos import modelos as m
from app.datos.mongo import get_mongo
from app.negocio.casos_uso.comun import calendario, hoy
from app.negocio.casos_uso.observaciones import listar_observaciones
from app.negocio.dominio.enums import ESTADOS_CON_PLAZO, EstadoSolicitud
from app.negocio.dominio.errores import NoEncontradoError

ETIQUETA_ESTADO = {
    "BORRADOR": "Borrador",
    "PRESENTADO": "Presentado - verificación de requisitos",
    "EN_EVALUACION": "En evaluación de zonificación",
    "EN_INSPECCION": "En inspección técnica (ITSE previa)",
    "PENDIENTE_DECISION": "Pendiente de decisión",
    "OBSERVADO": "Observado - pendiente de subsanación",
    "SUBSANADO": "Subsanado - en revisión",
    "LICENCIA_EMITIDA": "Licencia emitida",
    "DENEGADO": "Denegado",
    "IMPROCEDENTE": "Improcedente",
    "ABANDONADO": "Abandonado",
}


def serializar_mongo(valor: Any) -> Any:
    if isinstance(valor, ObjectId):
        return str(valor)
    if isinstance(valor, datetime | date):
        return valor.isoformat()
    if isinstance(valor, dict):
        return {("id" if k == "_id" else k): serializar_mongo(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [serializar_mongo(v) for v in valor]
    return valor


def eventos_de(id_solicitud: int) -> list[dict[str, Any]]:
    return serializar_mongo(list(get_mongo().eventos_expediente.find({"id_solicitud": id_solicitud}).sort("fecha", 1)))


def enmascarar(documento: str) -> str:
    return documento[:2] + "*" * (len(documento) - 4) + documento[-2:]


def resumen_solicitud(sol: m.Solicitud) -> dict[str, Any]:
    return {
        "id_solicitud": sol.id_solicitud,
        "codigo_expediente": sol.codigo_expediente,
        "estado": sol.estado,
        "estado_etiqueta": ETIQUETA_ESTADO[sol.estado],
        "nivel_riesgo": sol.nivel_riesgo or sol.establecimiento.nivel_riesgo_calculado,
        "tipo_itse": sol.tipo_itse,
        "etapa_observada": sol.etapa_observada,
        "procedimiento": sol.procedimiento.nombre,
        "establecimiento": sol.establecimiento.nombre_comercial,
        "solicitante": sol.solicitante.nombre_mostrar,
        "fecha_creacion": sol.fecha_creacion,
        "fecha_presentacion": sol.fecha_presentacion,
        "fecha_limite_evaluacion": sol.fecha_limite_evaluacion,
        "fecha_limite_subsanacion": sol.fecha_limite_subsanacion,
        "silencio_positivo_aplicable": sol.silencio_positivo_aplicable,
        "version": sol.version,
    }


def detalle_solicitud(sol: m.Solicitud) -> dict[str, Any]:
    est = sol.establecimiento
    s = sol.solicitante
    limite_poder = hoy().toordinal() - 30
    docs_por_req: dict[int, list[dict[str, Any]]] = {}
    for d in sol.documentos:
        if d.id_req_solicitud:
            docs_por_req.setdefault(d.id_req_solicitud, []).append(_doc(d))
    datos = resumen_solicitud(sol)
    datos.update(
        {
            "fecha_fin_vigencia_solicitada": sol.fecha_fin_vigencia_solicitada,
            "dias_suspendidos": sol.dias_suspendidos,
            "costo_derecho": sol.procedimiento.costo_derecho,
            "pago_confirmado": sol.pago_confirmado,
            "solicitante_detalle": {
                "tipo_persona": s.tipo_persona,
                "tipo_documento": s.tipo_documento,
                "numero_documento": s.numero_documento,
                "nombre": s.nombre_mostrar,
                "correo": s.correo,
                "telefono": s.telefono,
                "representantes": [
                    {
                        "dni": r.dni,
                        "nombre": f"{r.nombres} {r.apellidos}",
                        "cargo": r.cargo,
                        "partida_registral": r.partida_registral,
                        "fecha_vigencia_poder": r.fecha_vigencia_poder,
                        "poder_vencido": r.fecha_vigencia_poder.toordinal() < limite_poder,
                    }
                    for r in s.representantes
                ],
            },
            "establecimiento_detalle": {
                "id_establecimiento": est.id_establecimiento,
                "nombre_comercial": est.nombre_comercial,
                "direccion": est.direccion,
                "referencia": est.referencia,
                "zona": f"{est.zona.codigo} - {est.zona.descripcion}",
                "giro": f"{est.actividad.codigo_ciiu} - {est.actividad.descripcion}",
                "area_m2": est.area_m2,
                "aforo": est.aforo,
                "numero_pisos": est.numero_pisos,
                "tiene_sotano": est.tiene_sotano,
                "es_patrimonio_cultural": est.es_patrimonio_cultural,
                "nivel_riesgo_calculado": est.nivel_riesgo_calculado,
            },
            "requisitos": [
                {
                    "id_req_solicitud": r.id_req_solicitud,
                    "codigo": r.requisito.codigo,
                    "descripcion": r.requisito.descripcion,
                    "obligatorio": r.obligatorio,
                    "estado": r.estado,
                    "comentario_verificacion": r.comentario_verificacion,
                    "documentos": docs_por_req.get(r.id_req_solicitud, []),
                }
                for r in sol.requisitos
            ],
            "documentos_subsanacion": [_doc(d) for d in sol.documentos if d.tipo == "SUBSANACION"],
            "fotos_inspeccion": [_doc(d) for d in sol.documentos if d.tipo == "FOTO_INSPECCION"],
            "documentos_emitidos": [_doc(d) for d in sol.documentos if d.tipo in ("CARGO", "LICENCIA", "RESOLUCION")],
            "pagos": [
                {"monto": p.monto, "estado": p.estado, "codigo_operacion": p.codigo_operacion, "fecha": p.fecha}
                for p in sol.pagos
            ],
            "evaluacion": None
            if sol.evaluacion is None
            else {
                "resultado": sol.evaluacion.resultado,
                "sustento": sol.evaluacion.sustento,
                "nivel_riesgo_reclasificado": sol.evaluacion.nivel_riesgo_reclasificado,
                "fecha": sol.evaluacion.fecha,
            },
            "inspecciones": [
                {
                    "id_inspeccion": i.id_inspeccion,
                    "tipo": i.tipo,
                    "estado": i.estado,
                    "resultado": i.resultado,
                    "fecha_programada": i.fecha_programada,
                    "fecha_realizada": i.fecha_realizada,
                    "id_inspector": i.id_inspector,
                    "inspector": i.inspector.nombres,
                }
                for i in sol.inspecciones
            ],
            "decision": None
            if sol.decision is None
            else {"resultado": sol.decision.resultado, "sustento": sol.decision.sustento, "fecha": sol.decision.fecha},
            "licencia": None
            if sol.licencia is None
            else {
                "numero_licencia": sol.licencia.numero_licencia,
                "estado": sol.licencia.estado,
                "tipo_vigencia": sol.licencia.tipo_vigencia,
                "fecha_fin_vigencia": sol.licencia.fecha_fin_vigencia,
                "codigo_verificacion": sol.licencia.codigo_verificacion,
                "fecha_emision": sol.licencia.fecha_emision,
            },
            "observaciones": serializar_mongo(listar_observaciones(sol.id_solicitud)),
            "eventos": eventos_de(sol.id_solicitud),
        }
    )
    return datos


def _doc(d: m.Documento) -> dict[str, Any]:
    return {
        "id_documento": d.id_documento,
        "tipo": d.tipo,
        "nombre": d.nombre_original,
        "tipo_mime": d.tipo_mime,
        "tamano_bytes": d.tamano_bytes,
        "sha256": d.sha256,
        "fecha_subida": d.fecha_subida,
    }


def consulta_publica_expediente(db: Session, codigo: str, numero_documento: str) -> dict[str, Any]:
    sol = db.scalar(
        select(m.Solicitud)
        .join(m.Solicitante, m.Solicitud.id_solicitante == m.Solicitante.id_solicitante)
        .where(
            m.Solicitud.codigo_expediente == codigo.strip().upper(),
            m.Solicitante.numero_documento == numero_documento.strip(),
        )
    )
    if sol is None:
        raise NoEncontradoError("No se encontró información con los datos ingresados")
    return {
        "codigo_expediente": sol.codigo_expediente,
        "estado": sol.estado,
        "estado_etiqueta": ETIQUETA_ESTADO[sol.estado],
        "establecimiento": sol.establecimiento.nombre_comercial,
        "documento": enmascarar(sol.solicitante.numero_documento),
        "fecha_presentacion": sol.fecha_presentacion,
        "fecha_limite_evaluacion": sol.fecha_limite_evaluacion,
        "fecha_limite_subsanacion": sol.fecha_limite_subsanacion,
    }


def verificar_licencia(db: Session, codigo: str) -> dict[str, Any]:
    codigo = codigo.strip()
    lic = db.scalar(
        select(m.Licencia).where(
            (m.Licencia.codigo_verificacion == codigo.lower()) | (m.Licencia.numero_licencia == codigo.upper())
        )
    )
    if lic is None:
        raise NoEncontradoError("La licencia no existe en el registro municipal")
    estado = lic.estado
    if estado == "VIGENTE" and lic.fecha_fin_vigencia and lic.fecha_fin_vigencia < hoy():
        estado = "VENCIDA"
    est = lic.solicitud.establecimiento
    return {
        "numero_licencia": lic.numero_licencia,
        "estado": estado,
        "vigente": estado == "VIGENTE",
        "titular": lic.solicitud.solicitante.nombre_mostrar,
        "nombre_comercial": est.nombre_comercial,
        "direccion": est.direccion,
        "giro": f"{est.actividad.codigo_ciiu} - {est.actividad.descripcion}",
        "nivel_riesgo": lic.solicitud.nivel_riesgo,
        "fecha_emision": lic.fecha_emision,
        "tipo_vigencia": lic.tipo_vigencia,
        "fecha_fin_vigencia": lic.fecha_fin_vigencia,
    }


def indicadores(db: Session) -> dict[str, Any]:
    S = m.Solicitud
    por_estado = dict(db.execute(select(S.estado, func.count()).group_by(S.estado)).all())
    por_riesgo = dict(
        db.execute(
            select(S.nivel_riesgo, func.count())
            .join(m.Licencia, m.Licencia.id_solicitud == S.id_solicitud)
            .group_by(S.nivel_riesgo)
        ).all()
    )
    por_mes = [
        {"mes": mes, "total": total}
        for mes, total in db.execute(
            select(func.to_char(m.Licencia.fecha_emision, "YYYY-MM").label("mes"), func.count())
            .group_by("mes")
            .order_by("mes")
        ).all()
    ]
    manana = calendario(db).sumar_dias_habiles(hoy(), 1)
    por_vencer = db.scalar(
        select(func.count()).where(
            S.estado.in_([e.value for e in ESTADOS_CON_PLAZO]), S.fecha_limite_evaluacion <= manana
        )
    )
    silencio = db.scalar(select(func.count()).where(S.silencio_positivo_aplicable.is_(True)))
    promedio = db.scalar(
        select(func.avg(func.extract("epoch", m.Licencia.fecha_emision - S.fecha_presentacion) / 86400))
        .select_from(S)
        .join(m.Licencia, m.Licencia.id_solicitud == S.id_solicitud)
    )
    return {
        "por_estado": {k: por_estado.get(k, 0) for k in ETIQUETA_ESTADO},
        "licencias_por_riesgo": por_riesgo,
        "licencias_por_mes": por_mes,
        "por_vencer": por_vencer or 0,
        "silencio_positivo": silencio or 0,
        "dias_promedio_emision": round(float(promedio), 1) if promedio is not None else None,
        "total_expedientes": sum(v for k, v in por_estado.items() if k != EstadoSolicitud.BORRADOR),
    }


def auditoria(accion: str | None, id_usuario: int | None, limite: int = 200) -> list[dict[str, Any]]:
    filtro: dict[str, Any] = {}
    if accion:
        filtro["accion"] = accion
    if id_usuario:
        filtro["id_usuario"] = id_usuario
    return serializar_mongo(list(get_mongo().auditoria.find(filtro).sort("fecha", -1).limit(limite)))


def notificaciones(correo: str, limite: int = 50) -> list[dict[str, Any]]:
    return serializar_mongo(
        list(get_mongo().notificaciones.find({"destinatario": correo}).sort("fecha", -1).limit(limite))
    )
