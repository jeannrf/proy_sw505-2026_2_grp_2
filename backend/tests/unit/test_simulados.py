"""Pruebas de los adaptadores simulados de RENIEC, SUNAT y pasarela de pago."""

from decimal import Decimal

from app.integracion.simulados import IdentidadSimulada, PagoSimulado

ident = IdentidadSimulada()


def test_dni_valido_devuelve_nombres_deterministas():
    a = ident.consultar("DNI", "45678912")
    b = ident.consultar("DNI", "45678912")
    assert a.encontrado and a.valido and a.nombres and a == b


def test_dni_terminado_en_000_no_existe():
    assert not ident.consultar("DNI", "12345000").encontrado


def test_ruc_activo_y_habido():
    r = ident.consultar("RUC", "20123456781")
    assert r.valido and r.razon_social


def test_ruc_de_baja_o_no_habido_no_es_valido():
    assert ident.consultar("RUC", "20123456780").estado == "BAJA"
    assert not ident.consultar("RUC", "20123456780").valido
    assert not ident.consultar("RUC", "20123456789").valido


def test_ruc_con_prefijo_invalido():
    assert not ident.consultar("RUC", "30123456781").encontrado


def test_pago_aprobado_y_rechazado():
    pago = PagoSimulado()
    ok = pago.cobrar(Decimal("150"), "4111 1111 1111 1111", "SOL-1")
    assert ok.aprobado and ok.codigo_operacion and ok.codigo_operacion.startswith("OP-")
    no = pago.cobrar(Decimal("150"), "4111 1111 1111 0000", "SOL-1")
    assert not no.aprobado and no.codigo_operacion is None
    assert not pago.cobrar(Decimal("150"), "123", "SOL-1").aprobado
