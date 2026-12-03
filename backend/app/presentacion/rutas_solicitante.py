"""Rutas públicas, de autenticación y del solicitante (CUS-01 a CUS-06, CUS-12, CUS-15, CUS-16)."""

from typing import Any

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.datos import modelos as m
from app.datos.db import get_db
from app.documentos.almacenamiento import BUCKET_POR_TIPO, MAX_BYTES, servicio_documentos
from app.negocio.casos_uso import consultas, establecimientos, observaciones, registro, solicitudes
from app.negocio.casos_uso.comun import obtener_solicitud
from app.negocio.dominio.enums import Rol
from app.negocio.dominio.errores import NoEncontradoError, ValidacionError
from app.observabilidad.auditoria import auditar
from app.presentacion import esquemas as e
from app.seguridad.auth import UsuarioActual, crear_token, decodificar_token, requiere_rol, usuario_actual

router = APIRouter()
solo_solicitante = requiere_rol(Rol.SOLICITANTE)


def _sesion(u: UsuarioActual) -> dict[str, Any]:
    return {
        "access_token": crear_token(u),
        "refresh_token": crear_token(u, "refresh"),
        "token_type": "bearer",
        "usuario": {
            "id_usuario": u.id_usuario,
            "correo": u.correo,
            "nombres": u.nombres,
            "roles": sorted(u.roles),
            "id_solicitante": u.id_solicitante,
        },
    }


# ------------------------------------------------------------------ Autenticación (CUS-01)
@router.post("/auth/login", tags=["auth"])
def login(datos: e.LoginIn, request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    ip = request.headers.get("X-Real-IP") or (request.client.host if request.client else None)
    return _sesion(registro.iniciar_sesion(db, datos.correo, datos.password, ip))


@router.post("/auth/refresh", tags=["auth"])
def refrescar(datos: e.RefreshIn) -> dict[str, Any]:
    return _sesion(decodificar_token(datos.refresh_token, "refresh"))


@router.get("/auth/me", tags=["auth"])
def yo(u: UsuarioActual = Depends(usuario_actual)) -> dict[str, Any]:
    return {
        "id_usuario": u.id_usuario,
        "correo": u.correo,
        "nombres": u.nombres,
        "roles": sorted(u.roles),
        "id_solicitante": u.id_solicitante,
    }


# ------------------------------------------------------------------ Registro (CUS-02)
@router.get("/consultas/identidad/{tipo}/{numero}", tags=["registro"])
def consultar_identidad(tipo: str, numero: str) -> dict[str, Any]:
    if tipo not in ("DNI", "RUC"):
        raise ValidacionError("Tipo de documento inválido")
    datos = registro.consultar_identidad(tipo, numero)
    return {**datos.__dict__, "valido": datos.valido}


@router.post("/solicitantes", status_code=201, tags=["registro"])
def registrar(datos: e.RegistroIn, db: Session = Depends(get_db)) -> dict[str, Any]:
    reps = [registro.DatosRepresentante(**r.model_dump()) for r in datos.representantes]
    usuario = registro.registrar_solicitante(
        db, registro.DatosRegistro(**datos.model_dump(exclude={"representantes"}), representantes=reps)
    )
    return _sesion(registro.a_usuario_actual(usuario))


@router.get("/solicitantes/me", tags=["registro"])
def mi_perfil(u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)) -> dict[str, Any]:
    s = db.get(m.Solicitante, u.id_solicitante)
    assert s is not None
    return {
        "id_solicitante": s.id_solicitante,
        "tipo_persona": s.tipo_persona,
        "tipo_documento": s.tipo_documento,
        "numero_documento": s.numero_documento,
        "nombre": s.nombre_mostrar,
        "correo": s.correo,
        "telefono": s.telefono,
        "direccion_contacto": s.direccion_contacto,
        "representantes": [
            {
                "id_representante": r.id_representante,
                "dni": r.dni,
                "nombres": r.nombres,
                "apellidos": r.apellidos,
                "cargo": r.cargo,
                "partida_registral": r.partida_registral,
                "fecha_vigencia_poder": r.fecha_vigencia_poder,
            }
            for r in s.representantes
        ],
    }


@router.post("/solicitantes/me/representantes", status_code=201, tags=["registro"])
def agregar_representante(
    datos: e.RepresentanteIn, u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> dict[str, Any]:
    rep = registro.agregar_representante(db, u, registro.DatosRepresentante(**datos.model_dump()))
    return {"id_representante": rep.id_representante}


# ------------------------------------------------------------------ Catálogos
@router.get("/catalogos", tags=["catalogos"])
def catalogos(db: Session = Depends(get_db)) -> dict[str, Any]:
    return {
        "actividades": [
            {
                "id_actividad": a.id_actividad,
                "codigo_ciiu": a.codigo_ciiu,
                "descripcion": a.descripcion,
                "riesgo_base": a.riesgo_base,
                "activo": a.activo,
            }
            for a in db.scalars(select(m.ActividadEconomica).order_by(m.ActividadEconomica.codigo_ciiu))
        ],
        "zonas": [
            {"id_zona": z.id_zona, "codigo": z.codigo, "descripcion": z.descripcion}
            for z in db.scalars(select(m.Zona).order_by(m.Zona.id_zona))
        ],
        "procedimientos": [
            {
                "id_procedimiento": p.id_procedimiento,
                "codigo": p.codigo,
                "nombre": p.nombre,
                "costo_derecho": p.costo_derecho,
            }
            for p in db.scalars(select(m.Procedimiento).where(m.Procedimiento.activo.is_(True)))
        ],
    }


# ------------------------------------------------------------------ Establecimientos (CUS-03)
def _establecimiento(x: m.Establecimiento) -> dict[str, Any]:
    return {
        "id_establecimiento": x.id_establecimiento,
        "nombre_comercial": x.nombre_comercial,
        "direccion": x.direccion,
        "referencia": x.referencia,
        "codigo_catastral": x.codigo_catastral,
        "zona": f"{x.zona.codigo} - {x.zona.descripcion}",
        "id_zona": x.id_zona,
        "giro": f"{x.actividad.codigo_ciiu} - {x.actividad.descripcion}",
        "id_actividad": x.id_actividad,
        "area_m2": x.area_m2,
        "aforo": x.aforo,
        "numero_pisos": x.numero_pisos,
        "tiene_sotano": x.tiene_sotano,
        "es_patrimonio_cultural": x.es_patrimonio_cultural,
        "nivel_riesgo_calculado": x.nivel_riesgo_calculado,
    }


@router.post("/establecimientos/riesgo", tags=["establecimientos"])
def calcular_riesgo(
    datos: e.RiesgoIn, _: UsuarioActual = Depends(usuario_actual), db: Session = Depends(get_db)
) -> dict[str, Any]:
    r = establecimientos.calcular_riesgo(db, datos.id_actividad, datos.area_m2, datos.aforo)
    return {"nivel": r.nivel, "tipo_itse": r.tipo_itse, "detalle": r.detalle}


@router.post("/establecimientos", status_code=201, tags=["establecimientos"])
def crear_establecimiento(
    datos: e.EstablecimientoIn, u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> dict[str, Any]:
    est = establecimientos.registrar_establecimiento(db, u, establecimientos.DatosEstablecimiento(**datos.model_dump()))
    return _establecimiento(est)


@router.get("/establecimientos", tags=["establecimientos"])
def mis_establecimientos(
    u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    return [_establecimiento(x) for x in establecimientos.listar_establecimientos(db, u)]


@router.get("/establecimientos/{id_est}/requisitos/{id_procedimiento}", tags=["establecimientos"])
def requisitos_previos(
    id_est: int, id_procedimiento: int, u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    est = establecimientos.obtener_establecimiento(db, u, id_est)
    return [
        {"codigo": r.codigo, "descripcion": r.descripcion, "obligatorio": r.obligatorio}
        for r in solicitudes.requisitos_aplicables(db, est, id_procedimiento)
    ]


# ------------------------------------------------------------------ Solicitudes (CUS-04/05/06/12/15)
@router.post("/solicitudes", status_code=201, tags=["solicitudes"])
def crear_solicitud(
    datos: e.SolicitudIn, u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> dict[str, Any]:
    sol = solicitudes.crear_solicitud(db, u, datos.id_establecimiento, datos.id_procedimiento, datos.fecha_fin_vigencia)
    return {"id_solicitud": sol.id_solicitud}


@router.get("/mis-solicitudes", tags=["solicitudes"])
def mis_solicitudes(
    u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> list[dict[str, Any]]:
    return [consultas.resumen_solicitud(s) for s in solicitudes.mis_solicitudes(db, u)]


@router.get("/solicitudes/{id_solicitud}", tags=["solicitudes"])
def ver_solicitud(
    id_solicitud: int, u: UsuarioActual = Depends(usuario_actual), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return consultas.detalle_solicitud(obtener_solicitud(db, id_solicitud, u))


@router.delete("/solicitudes/{id_solicitud}", status_code=204, tags=["solicitudes"])
def eliminar_solicitud(
    id_solicitud: int, u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> None:
    solicitudes.eliminar_borrador(db, u, id_solicitud)


@router.post("/solicitudes/{id_solicitud}/documentos", status_code=201, tags=["solicitudes"])
async def subir_documento(
    id_solicitud: int,
    archivo: UploadFile = File(...),
    id_req_solicitud: int | None = Form(default=None),
    u: UsuarioActual = Depends(solo_solicitante),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    contenido = await archivo.read(MAX_BYTES + 1)
    doc = solicitudes.cargar_documento(db, u, id_solicitud, contenido, archivo.filename, id_req_solicitud)
    return {"id_documento": doc.id_documento, "nombre": doc.nombre_original, "sha256": doc.sha256}


@router.post("/solicitudes/{id_solicitud}/pagos", status_code=201, tags=["solicitudes"])
def pagar(
    id_solicitud: int, datos: e.PagoIn, u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> dict[str, Any]:
    pago = solicitudes.pagar(db, u, id_solicitud, datos.numero_tarjeta)
    return {"estado": pago.estado, "codigo_operacion": pago.codigo_operacion, "monto": pago.monto}


@router.post("/solicitudes/{id_solicitud}/presentar", tags=["solicitudes"])
def presentar(
    id_solicitud: int, datos: e.PresentarIn, u: UsuarioActual = Depends(solo_solicitante), db: Session = Depends(get_db)
) -> dict[str, Any]:
    sol = solicitudes.presentar(db, u, id_solicitud, datos.acepta_declaracion)
    return {
        "codigo_expediente": sol.codigo_expediente,
        "estado": sol.estado,
        "fecha_limite_evaluacion": sol.fecha_limite_evaluacion,
    }


@router.post("/solicitudes/{id_solicitud}/subsanacion", tags=["solicitudes"])
def subsanar(
    id_solicitud: int,
    datos: e.SubsanacionIn,
    u: UsuarioActual = Depends(solo_solicitante),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    observaciones.subsanar(
        db, u, id_solicitud, [observaciones.RespuestaObservacion(**r.model_dump()) for r in datos.respuestas]
    )
    return {"estado": "SUBSANADO"}


@router.get("/documentos/{id_documento}/descarga", tags=["solicitudes"])
def descargar(
    id_documento: int, request: Request, u: UsuarioActual = Depends(usuario_actual), db: Session = Depends(get_db)
) -> StreamingResponse:
    doc = db.get(m.Documento, id_documento)
    if doc is None:
        raise NoEncontradoError("Documento no encontrado")
    obtener_solicitud(db, doc.id_solicitud, u)  # verifica propiedad o rol interno
    auditar("DESCARGA_DOCUMENTO", u.id_usuario, f"documento/{id_documento}", "OK", request.headers.get("X-Real-IP"))
    return StreamingResponse(
        servicio_documentos.leer(BUCKET_POR_TIPO[doc.tipo], doc.clave_objeto),
        media_type=doc.tipo_mime,
        headers={"Content-Disposition": f'inline; filename="{doc.nombre_original}"'},
    )


@router.get("/notificaciones", tags=["solicitudes"])
def mis_notificaciones(u: UsuarioActual = Depends(usuario_actual)) -> list[dict[str, Any]]:
    return consultas.notificaciones(u.correo)


# ------------------------------------------------------------------ Consulta pública (CUS-16)
@router.get("/publico/expedientes", tags=["publico"])
def consulta_expediente(codigo: str, documento: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return consultas.consulta_publica_expediente(db, codigo, documento)


@router.get("/publico/licencias/{codigo}", tags=["publico"])
def consulta_licencia(codigo: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    return consultas.verificar_licencia(db, codigo)
