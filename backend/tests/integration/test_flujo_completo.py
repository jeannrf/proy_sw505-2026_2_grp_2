"""Flujo completo del expediente contra las bases reales (CUS-01 a CUS-20).

Escenario A: bar de riesgo ALTO → observación y subsanación → zonificación COMPATIBLE → ITSE previa
             FAVORABLE con foto → aprobación → licencia con QR verificable.
Escenario B: restaurante en zona residencial → NO_COMPATIBLE → no se puede aprobar → denegatoria.
"""

from datetime import datetime, timedelta

from app.config import ZONA_HORARIA
from tests.integration.conftest import PDF, PNG

API = "/api/v1"


def _crear_expediente(client, cab, catalogo, ciiu, zona, area, aforo):
    r = client.post(
        f"{API}/establecimientos",
        headers=cab,
        json={
            "nombre_comercial": f"Local {ciiu}",
            "direccion": "Av. Las Pruebas 123",
            "id_zona": catalogo["zona"][zona],
            "id_actividad": catalogo["actividad"][ciiu],
            "area_m2": area,
            "aforo": aforo,
            "numero_pisos": 1,
        },
    )
    assert r.status_code == 201, r.text
    est = r.json()
    r = client.post(
        f"{API}/solicitudes",
        headers=cab,
        json={
            "id_establecimiento": est["id_establecimiento"],
            "id_procedimiento": catalogo["procedimiento"]["LF_INDETERMINADA"],
        },
    )
    assert r.status_code == 201, r.text
    return est, r.json()["id_solicitud"]


def _completar_y_presentar(client, cab, id_sol):
    det = client.get(f"{API}/solicitudes/{id_sol}", headers=cab).json()
    for req in det["requisitos"]:
        if req["obligatorio"] and req["codigo"] != "DJ_SOLICITUD":
            r = client.post(
                f"{API}/solicitudes/{id_sol}/documentos",
                headers=cab,
                files={"archivo": (f"{req['codigo']}.pdf", PDF, "application/pdf")},
                data={"id_req_solicitud": str(req["id_req_solicitud"])},
            )
            assert r.status_code == 201, r.text
    r = client.post(f"{API}/solicitudes/{id_sol}/pagos", headers=cab, json={"numero_tarjeta": "4111111111111111"})
    assert r.status_code == 201, r.text
    r = client.post(f"{API}/solicitudes/{id_sol}/presentar", headers=cab, json={"acepta_declaracion": True})
    assert r.status_code == 200, r.text
    return r.json()


def _detalle(client, cab, id_sol):
    r = client.get(f"{API}/solicitudes/{id_sol}", headers=cab)
    assert r.status_code == 200, r.text
    return r.json()


def test_escenario_a_riesgo_alto_hasta_licencia(client, login, nuevo_solicitante, catalogo):
    cab, dni, _ = nuevo_solicitante()

    # CUS-03: bar (CIIU 5630, riesgo base ALTO) en comercio zonal → riesgo ALTO, ITSE previa
    est, id_sol = _crear_expediente(client, cab, catalogo, "5630", "CZ", 150, 120)
    assert est["nivel_riesgo_calculado"] == "ALTO"

    # RN-03: no puede haber dos trámites en curso para el mismo establecimiento
    r = client.post(
        f"{API}/solicitudes",
        headers=cab,
        json={
            "id_establecimiento": est["id_establecimiento"],
            "id_procedimiento": catalogo["procedimiento"]["LF_INDETERMINADA"],
        },
    )
    assert r.status_code == 409

    # RF-302: riesgo ALTO exige los requisitos de ITSE previa
    det = _detalle(client, cab, id_sol)
    codigos = {req["codigo"] for req in det["requisitos"]}
    assert {"PLANO_UBICACION", "PLANO_ELECTRICO", "PLAN_SEGURIDAD", "CERT_POZO_TIERRA"} <= codigos
    assert "DJ_SEGURIDAD" not in codigos

    # RF-401 y RN-05: no se presenta incompleto ni sin pago
    r = client.post(f"{API}/solicitudes/{id_sol}/presentar", headers=cab, json={"acepta_declaracion": True})
    assert r.status_code == 409 and r.json()["error"]["detalle"]["faltantes"]

    # RN-11: se rechaza un archivo que no es PDF/JPG/PNG aunque tenga extensión .pdf
    req1 = next(x for x in det["requisitos"] if x["codigo"] == "PLANO_UBICACION")
    r = client.post(
        f"{API}/solicitudes/{id_sol}/documentos",
        headers=cab,
        files={"archivo": ("virus.pdf", b"MZ\x90\x00ejecutable", "application/pdf")},
        data={"id_req_solicitud": str(req1["id_req_solicitud"])},
    )
    assert r.status_code == 422

    # CUS-06 flujo 3a: tarjeta terminada en 0000 es rechazada
    r = client.post(f"{API}/solicitudes/{id_sol}/pagos", headers=cab, json={"numero_tarjeta": "4111111111110000"})
    assert r.status_code == 422

    presentado = _completar_y_presentar(client, cab, id_sol)
    assert presentado["codigo_expediente"].startswith("LF-")
    assert presentado["estado"] == "PRESENTADO"
    codigo = presentado["codigo_expediente"]

    # El cargo PDF se generó y se puede descargar
    det = _detalle(client, cab, id_sol)
    cargo = next(d for d in det["documentos_emitidos"] if d["tipo"] == "CARGO")
    r = client.get(f"{API}/documentos/{cargo['id_documento']}/descarga", headers=cab)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")

    # Propiedad: otro solicitante no ve el expediente
    otro, _, _ = nuevo_solicitante()
    assert client.get(f"{API}/solicitudes/{id_sol}", headers=otro).status_code == 404
    assert client.get(f"{API}/documentos/{cargo['id_documento']}/descarga", headers=otro).status_code == 404

    # CUS-07: mesa de partes ve el expediente en su bandeja y observa un requisito
    mesa = login("mesapartes@simulif.pe")
    assert id_sol in [s["id_solicitud"] for s in client.get(f"{API}/bandeja", headers=mesa).json()]
    assert (
        client.put(
            f"{API}/solicitudes/{id_sol}/verificacion", headers=login("evaluador@simulif.pe"), json={"requisitos": []}
        ).status_code
        == 403
    )
    marcas = [
        {
            "id_req_solicitud": r["id_req_solicitud"],
            "conforme": r["codigo"] != "PLAN_SEGURIDAD",
            "comentario": "El plan no indica rutas de evacuación" if r["codigo"] == "PLAN_SEGURIDAD" else None,
        }
        for r in det["requisitos"]
    ]
    r = client.put(f"{API}/solicitudes/{id_sol}/verificacion", headers=mesa, json={"requisitos": marcas})
    assert r.status_code == 200 and r.json()["estado"] == "OBSERVADO"

    # CUS-12: el solicitante responde con un documento nuevo
    det = _detalle(client, cab, id_sol)
    obs = [o for o in det["observaciones"] if o["estado"] == "ABIERTA"]
    assert len(obs) == 1 and det["fecha_limite_subsanacion"]
    r = client.post(
        f"{API}/solicitudes/{id_sol}/documentos",
        headers=cab,
        files={"archivo": ("plan_v2.pdf", PDF, "application/pdf")},
    )
    assert r.status_code == 201, r.text
    r = client.post(
        f"{API}/solicitudes/{id_sol}/subsanacion",
        headers=cab,
        json={
            "respuestas": [
                {
                    "id_observacion": obs[0]["id"],
                    "texto": "Adjunto plan corregido",
                    "ids_documento": [r.json()["id_documento"]],
                }
            ]
        },
    )
    assert r.status_code == 200, r.text
    assert _detalle(client, cab, id_sol)["estado"] == "SUBSANADO"

    # CUS-11: mesa de partes levanta la observación → vuelve a PRESENTADO y verifica todo conforme
    r = client.put(
        f"{API}/solicitudes/{id_sol}/observaciones/revision",
        headers=mesa,
        json={"revisiones": [{"id_observacion": obs[0]["id"], "levantada": True}]},
    )
    assert r.status_code == 200 and r.json()["estado"] == "PRESENTADO", r.text
    marcas = [{"id_req_solicitud": m["id_req_solicitud"], "conforme": True} for m in marcas]
    r = client.put(f"{API}/solicitudes/{id_sol}/verificacion", headers=mesa, json={"requisitos": marcas})
    assert r.status_code == 200 and r.json()["estado"] == "EN_EVALUACION"

    # CUS-08: zonificación COMPATIBLE con riesgo ALTO → EN_INSPECCION
    evaluador = login("evaluador@simulif.pe")
    sug = client.get(f"{API}/solicitudes/{id_sol}/zonificacion/sugerencia", headers=evaluador).json()
    assert sug["resultado_sugerido"] == "COMPATIBLE"
    r = client.put(
        f"{API}/solicitudes/{id_sol}/zonificacion",
        headers=evaluador,
        json={"resultado": "COMPATIBLE", "sustento": "Giro permitido en comercio zonal"},
    )
    assert r.status_code == 200 and r.json()["estado"] == "EN_INSPECCION"

    # CUS-09: el jefe programa la ITSE previa (no se acepta fecha pasada)
    jefe = login("jefe@simulif.pe")
    inspectores = client.get(f"{API}/usuarios/inspectores", headers=jefe).json()
    id_inspector = next(i["id_usuario"] for i in inspectores if i["correo"] == "inspector@simulif.pe")
    pasado = (datetime.now(ZONA_HORARIA) - timedelta(days=1)).isoformat()
    r = client.post(
        f"{API}/solicitudes/{id_sol}/inspecciones",
        headers=jefe,
        json={"id_inspector": id_inspector, "fecha_programada": pasado},
    )
    assert r.status_code == 422
    futuro = (datetime.now(ZONA_HORARIA) + timedelta(days=2, minutes=id_sol % 997)).replace(microsecond=0).isoformat()
    r = client.post(
        f"{API}/solicitudes/{id_sol}/inspecciones",
        headers=jefe,
        json={"id_inspector": id_inspector, "fecha_programada": futuro},
    )
    assert r.status_code == 201, r.text
    id_insp = r.json()["id_inspeccion"]

    # CUS-10: el inspector usa la plantilla de bares, sube una foto y registra FAVORABLE
    inspector = login("inspector@simulif.pe")
    assert (
        client.get(f"{API}/inspecciones/{id_insp}/plantilla", headers=login("inspector2@simulif.pe")).status_code == 403
    )
    plantilla = client.get(f"{API}/inspecciones/{id_insp}/plantilla", headers=inspector).json()
    assert plantilla["nombre"] == "Bares y discotecas"
    r = client.post(
        f"{API}/inspecciones/{id_insp}/fotos", headers=inspector, files={"archivo": ("extintor.png", PNG, "image/png")}
    )
    assert r.status_code == 201, r.text
    id_foto = r.json()["id_documento"]
    items = [
        {
            "codigo": i["codigo"],
            "pregunta": i["pregunta"],
            "respuesta": "CUMPLE",
            "ids_foto": [id_foto] if n == 0 else [],
        }
        for n, i in enumerate(plantilla["items"])
    ]
    r = client.put(
        f"{API}/inspecciones/{id_insp}/resultado", headers=inspector, json={"items": items, "resultado": "FAVORABLE"}
    )
    assert r.status_code == 200 and r.json()["estado"] == "PENDIENTE_DECISION", r.text

    # CUS-13/14: el jefe aprueba y se emite la licencia con QR
    r = client.post(
        f"{API}/solicitudes/{id_sol}/decision",
        headers=jefe,
        json={"resultado": "APROBADA", "sustento": "Cumple zonificación e ITSE previa favorable"},
    )
    assert r.status_code == 200, r.text
    lic = r.json()
    assert lic["numero_licencia"].startswith("LIC-") and len(lic["codigo_verificacion"]) == 32

    det = _detalle(client, cab, id_sol)
    assert det["estado"] == "LICENCIA_EMITIDA" and det["licencia"]["estado"] == "VIGENTE"
    pdf = next(d for d in det["documentos_emitidos"] if d["tipo"] == "LICENCIA")
    assert client.get(f"{API}/documentos/{pdf['id_documento']}/descarga", headers=cab).content.startswith(b"%PDF")
    assert len(det["fotos_inspeccion"]) == 1

    # RN-14: la bitácora registra todas las transiciones en orden
    transiciones = [(e["estado_anterior"], e["estado_nuevo"]) for e in det["eventos"] if e["tipo"] == "CAMBIO_ESTADO"]
    assert transiciones == [
        ("BORRADOR", "PRESENTADO"),
        ("PRESENTADO", "OBSERVADO"),
        ("OBSERVADO", "SUBSANADO"),
        ("SUBSANADO", "PRESENTADO"),
        ("PRESENTADO", "EN_EVALUACION"),
        ("EN_EVALUACION", "EN_INSPECCION"),
        ("EN_INSPECCION", "PENDIENTE_DECISION"),
        ("PENDIENTE_DECISION", "LICENCIA_EMITIDA"),
    ]

    # CUS-16: verificación pública por código y consulta de estado con documento enmascarado
    r = client.get(f"{API}/publico/licencias/{lic['codigo_verificacion']}")
    assert r.status_code == 200 and r.json()["vigente"] is True
    r = client.get(f"{API}/publico/expedientes", params={"codigo": codigo, "documento": dni})
    assert r.status_code == 200 and r.json()["estado"] == "LICENCIA_EMITIDA" and dni not in r.json()["documento"]
    assert (
        client.get(f"{API}/publico/expedientes", params={"codigo": codigo, "documento": "12345678"}).status_code == 404
    )

    # CUS-19: indicadores y auditoría
    ind = client.get(f"{API}/reportes/indicadores", headers=jefe).json()
    assert ind["por_estado"]["LICENCIA_EMITIDA"] >= 1
    acciones = {a["accion"] for a in client.get(f"{API}/auditoria", headers=jefe).json()}
    assert {"LOGIN_OK", "DESCARGA_DOCUMENTO"} <= acciones


def test_escenario_b_no_compatible_se_deniega(client, login, nuevo_solicitante, catalogo):
    cab, _, _ = nuevo_solicitante()
    # Restaurante (5610, MEDIO) en residencial de densidad media: la tabla lo marca NO compatible
    est, id_sol = _crear_expediente(client, cab, catalogo, "5610", "RDM", 60, 30)
    assert est["nivel_riesgo_calculado"] == "MEDIO"
    det = _detalle(client, cab, id_sol)
    assert "DJ_SEGURIDAD" in {r["codigo"] for r in det["requisitos"]}
    _completar_y_presentar(client, cab, id_sol)

    mesa = login("mesapartes@simulif.pe")
    det = _detalle(client, mesa, id_sol)
    marcas = [{"id_req_solicitud": r["id_req_solicitud"], "conforme": True} for r in det["requisitos"]]
    assert (
        client.put(f"{API}/solicitudes/{id_sol}/verificacion", headers=mesa, json={"requisitos": marcas}).json()[
            "estado"
        ]
        == "EN_EVALUACION"
    )

    evaluador = login("evaluador@simulif.pe")
    assert (
        client.get(f"{API}/solicitudes/{id_sol}/zonificacion/sugerencia", headers=evaluador).json()[
            "resultado_sugerido"
        ]
        == "NO_COMPATIBLE"
    )
    r = client.put(
        f"{API}/solicitudes/{id_sol}/zonificacion",
        headers=evaluador,
        json={"resultado": "NO_COMPATIBLE", "sustento": "Uso comercial no permitido en zona RDM"},
    )
    assert r.json()["estado"] == "PENDIENTE_DECISION"

    jefe = login("jefe@simulif.pe")
    # RN-08: no se puede aprobar sin compatibilidad
    r = client.post(
        f"{API}/solicitudes/{id_sol}/decision",
        headers=jefe,
        json={"resultado": "APROBADA", "sustento": "Intento de aprobación indebida"},
    )
    assert r.status_code == 409
    r = client.post(
        f"{API}/solicitudes/{id_sol}/decision",
        headers=jefe,
        json={"resultado": "DENEGADA", "sustento": "Uso no compatible con la zonificación"},
    )
    assert r.status_code == 200, r.text
    det = _detalle(client, cab, id_sol)
    assert det["estado"] == "DENEGADO"
    assert any(d["tipo"] == "RESOLUCION" for d in det["documentos_emitidos"])
    # Estado final: no admite más transiciones
    assert (
        client.post(
            f"{API}/solicitudes/{id_sol}/decision",
            headers=jefe,
            json={"resultado": "APROBADA", "sustento": "Segundo intento indebido"},
        ).status_code
        == 409
    )


def test_borrador_se_puede_eliminar(client, nuevo_solicitante, catalogo):
    cab, _, _ = nuevo_solicitante()
    _, id_sol = _crear_expediente(client, cab, catalogo, "4711", "CV", 40, 10)
    det = _detalle(client, cab, id_sol)
    req = next(r for r in det["requisitos"] if r["codigo"] == "DJ_SEGURIDAD")
    client.post(
        f"{API}/solicitudes/{id_sol}/documentos",
        headers=cab,
        files={"archivo": ("dj.pdf", PDF, "application/pdf")},
        data={"id_req_solicitud": str(req["id_req_solicitud"])},
    )
    assert client.delete(f"{API}/solicitudes/{id_sol}", headers=cab).status_code == 204
    assert client.get(f"{API}/solicitudes/{id_sol}", headers=cab).status_code == 404


def test_registro_duplicado_y_bloqueo_por_intentos(client, nuevo_solicitante):
    _, dni, correo = nuevo_solicitante()
    r = client.post(
        f"{API}/solicitantes",
        json={"tipo_persona": "NATURAL", "numero_documento": dni, "correo": "otro" + correo, "password": "Clave12345"},
    )
    assert r.status_code == 409  # RN-10
    for _ in range(5):
        assert client.post(f"{API}/auth/login", json={"correo": correo, "password": "incorrecta"}).status_code == 401
    r = client.post(f"{API}/auth/login", json={"correo": correo, "password": "Clave12345"})
    assert r.status_code == 401 and "bloqueada" in r.json()["error"]["mensaje"]


def test_ruc_de_baja_no_se_registra(client):
    r = client.post(
        f"{API}/solicitantes",
        json={
            "tipo_persona": "JURIDICA",
            "numero_documento": "20111111110",
            "correo": "baja@prueba.pe",
            "password": "Clave12345",
            "representantes": [],
        },
    )
    assert r.status_code == 422


def test_control_de_plazos_y_health(client, login):
    r = client.post(f"{API}/admin/tareas/plazos", headers=login("admin@simulif.pe"))
    assert r.status_code == 200 and set(r.json()) == {"abandonados", "alertas", "silencio_positivo"}
    salud = client.get("/api/health").json()
    assert salud == {"status": "ok", "postgres": "ok", "mongo": "ok", "minio": "ok"}
