"""Rutas de funcionarios y administración (CUS-07 a CUS-11, CUS-13, CUS-17 a CUS-19)."""

from typing import Any

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.datos import modelos as m
from app.datos.db import get_db
from app.documentos.almacenamiento import MAX_BYTES
from app.negocio.casos_uso import admin, consultas, observaciones, plazos, tramite
from app.negocio.dominio.enums import Rol
from app.presentacion import esquemas as e
from app.seguridad.auth import UsuarioActual, requiere_rol

router = APIRouter()

internos = requiere_rol(Rol.MESA_PARTES, Rol.EVALUADOR, Rol.INSPECTOR, Rol.JEFE, Rol.ADMIN)
mesa = requiere_rol(Rol.MESA_PARTES)
evaluador = requiere_rol(Rol.EVALUADOR)
inspector = requiere_rol(Rol.INSPECTOR)
jefe = requiere_rol(Rol.JEFE)
solo_admin = requiere_rol(Rol.ADMIN)
jefe_o_admin = requiere_rol(Rol.JEFE, Rol.ADMIN)
observadores = requiere_rol(Rol.MESA_PARTES, Rol.EVALUADOR, Rol.INSPECTOR)


# ------------------------------------------------------------------ Bandeja (CUS-17)
@router.get("/bandeja", tags=["tramite"])
def ver_bandeja(
    estado: str | None = None,
    riesgo: str | None = None,
    u: UsuarioActual = Depends(internos),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return [consultas.resumen_solicitud(s) for s in tramite.bandeja(db, u, estado, riesgo)]


@router.get("/usuarios/inspectores", tags=["tramite"])
def inspectores(_: UsuarioActual = Depends(jefe), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    filas = db.scalars(
        select(m.Usuario)
        .join(m.UsuarioRol)
        .join(m.Rol)
        .where(m.Rol.codigo == Rol.INSPECTOR, m.Usuario.activo.is_(True))
    ).unique()
    return [{"id_usuario": x.id_usuario, "nombres": x.nombres, "correo": x.correo} for x in filas]


# ------------------------------------------------------------------ Verificación (CUS-07)
@router.put("/solicitudes/{id_solicitud}/verificacion", tags=["tramite"])
def verificar(
    id_solicitud: int, datos: e.VerificacionIn, u: UsuarioActual = Depends(mesa), db: Session = Depends(get_db)
) -> dict[str, str]:
    marcas = [tramite.MarcaRequisito(**x.model_dump()) for x in datos.requisitos]
    return {"estado": tramite.verificar_requisitos(db, u, id_solicitud, marcas)}


# ------------------------------------------------------------------ Zonificación (CUS-08)
@router.get("/solicitudes/{id_solicitud}/zonificacion/sugerencia", tags=["tramite"])
def sugerencia(
    id_solicitud: int, _: UsuarioActual = Depends(evaluador), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return tramite.sugerencia_zonificacion(db, id_solicitud)


@router.put("/solicitudes/{id_solicitud}/zonificacion", tags=["tramite"])
def evaluar(
    id_solicitud: int, datos: e.ZonificacionIn, u: UsuarioActual = Depends(evaluador), db: Session = Depends(get_db)
) -> dict[str, str]:
    estado = tramite.evaluar_zonificacion(
        db, u, id_solicitud, datos.resultado, datos.sustento, datos.nivel_riesgo_reclasificado
    )
    return {"estado": estado}


# ------------------------------------------------------------------ Observaciones (CUS-11)
@router.post("/solicitudes/{id_solicitud}/observaciones", tags=["tramite"])
def observar(
    id_solicitud: int, datos: e.ObservacionesIn, u: UsuarioActual = Depends(observadores), db: Session = Depends(get_db)
) -> dict[str, str]:
    items = [observaciones.NuevaObservacion(o.texto, o.codigo_requisito) for o in datos.observaciones]
    observaciones.registrar_observaciones(db, u, id_solicitud, items)
    return {"estado": "OBSERVADO"}


@router.put("/solicitudes/{id_solicitud}/observaciones/revision", tags=["tramite"])
def revisar(
    id_solicitud: int, datos: e.RevisionesIn, u: UsuarioActual = Depends(observadores), db: Session = Depends(get_db)
) -> dict[str, str]:
    revs = [observaciones.RevisionObservacion(**r.model_dump()) for r in datos.revisiones]
    return {"estado": observaciones.revisar_subsanacion(db, u, id_solicitud, revs)}


# ------------------------------------------------------------------ Inspección (CUS-09, CUS-10)
@router.post("/solicitudes/{id_solicitud}/inspecciones", status_code=201, tags=["tramite"])
def programar(
    id_solicitud: int, datos: e.ProgramarInspeccionIn, u: UsuarioActual = Depends(jefe), db: Session = Depends(get_db)
) -> dict[str, Any]:
    insp = tramite.programar_inspeccion(db, u, id_solicitud, datos.id_inspector, datos.fecha_programada)
    return {"id_inspeccion": insp.id_inspeccion, "tipo": insp.tipo}


@router.get("/inspecciones/{id_inspeccion}/plantilla", tags=["tramite"])
def plantilla(
    id_inspeccion: int, u: UsuarioActual = Depends(inspector), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return tramite.plantilla_inspeccion(db, u, id_inspeccion)


@router.post("/inspecciones/{id_inspeccion}/fotos", status_code=201, tags=["tramite"])
async def subir_foto(
    id_inspeccion: int,
    archivo: UploadFile = File(...),
    u: UsuarioActual = Depends(inspector),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    doc = tramite.subir_foto_inspeccion(db, u, id_inspeccion, await archivo.read(MAX_BYTES + 1), archivo.filename)
    return {"id_documento": doc.id_documento, "nombre": doc.nombre_original}


@router.put("/inspecciones/{id_inspeccion}/resultado", tags=["tramite"])
def registrar_inspeccion(
    id_inspeccion: int,
    datos: e.ResultadoInspeccionIn,
    u: UsuarioActual = Depends(inspector),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    items = [tramite.ItemInspeccion(**i.model_dump()) for i in datos.items]
    estado = tramite.registrar_inspeccion(db, u, id_inspeccion, items, datos.resultado, datos.observaciones)
    return {"estado": estado}


# ------------------------------------------------------------------ Decisión (CUS-13, CUS-14)
@router.post("/solicitudes/{id_solicitud}/decision", tags=["tramite"])
def decidir(
    id_solicitud: int, datos: e.DecisionIn, u: UsuarioActual = Depends(jefe), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return tramite.decidir(db, u, id_solicitud, datos.resultado, datos.sustento)


# ------------------------------------------------------------------ Reportes y auditoría (CUS-19)
@router.get("/reportes/indicadores", tags=["reportes"])
def ver_indicadores(_: UsuarioActual = Depends(jefe_o_admin), db: Session = Depends(get_db)) -> dict[str, Any]:
    return consultas.indicadores(db)


@router.get("/auditoria", tags=["reportes"])
def ver_auditoria(
    accion: str | None = None, id_usuario: int | None = None, _: UsuarioActual = Depends(jefe_o_admin)
) -> list[dict[str, Any]]:
    return consultas.auditoria(accion, id_usuario)


# ------------------------------------------------------------------ Administración (CUS-18)
def _usuario(x: m.Usuario) -> dict[str, Any]:
    return {
        "id_usuario": x.id_usuario,
        "correo": x.correo,
        "nombres": x.nombres,
        "activo": x.activo,
        "roles": x.codigos_rol,
        "bloqueado_hasta": x.bloqueado_hasta,
    }


@router.get("/admin/usuarios", tags=["admin"])
def usuarios(_: UsuarioActual = Depends(solo_admin), db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    return [_usuario(x) for x in admin.listar_usuarios(db)]


@router.post("/admin/usuarios", status_code=201, tags=["admin"])
def crear_usuario(
    datos: e.UsuarioInternoIn, _: UsuarioActual = Depends(solo_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return _usuario(admin.crear_usuario_interno(db, datos.correo, datos.nombres, datos.password, datos.roles))


@router.patch("/admin/usuarios/{id_usuario}", tags=["admin"])
def activar_usuario(
    id_usuario: int, datos: e.ActivoIn, _: UsuarioActual = Depends(solo_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    return _usuario(admin.cambiar_estado_usuario(db, id_usuario, datos.activo))


@router.get("/admin/parametros", tags=["admin"])
def parametros(_: UsuarioActual = Depends(solo_admin), db: Session = Depends(get_db)) -> list[dict[str, str]]:
    return [{"clave": p.clave, "valor": p.valor, "descripcion": p.descripcion} for p in admin.listar_parametros(db)]


@router.put("/admin/parametros/{clave}", tags=["admin"])
def actualizar_parametro(
    clave: str, datos: e.ParametroIn, _: UsuarioActual = Depends(solo_admin), db: Session = Depends(get_db)
) -> dict[str, str]:
    p = admin.actualizar_parametro(db, clave, datos.valor)
    return {"clave": p.clave, "valor": p.valor}


@router.patch("/admin/actividades/{id_actividad}", tags=["admin"])
def activar_actividad(
    id_actividad: int, datos: e.ActivoIn, _: UsuarioActual = Depends(solo_admin), db: Session = Depends(get_db)
) -> dict[str, Any]:
    a = admin.cambiar_estado_actividad(db, id_actividad, datos.activo)
    return {"id_actividad": a.id_actividad, "activo": a.activo}


@router.post("/admin/tareas/plazos", tags=["admin"])
def ejecutar_plazos(_: UsuarioActual = Depends(solo_admin), db: Session = Depends(get_db)) -> dict[str, int]:
    """Ejecuta manualmente el control de plazos (útil para la demo; normalmente lo corre el planificador)."""
    return plazos.controlar_plazos(db)
