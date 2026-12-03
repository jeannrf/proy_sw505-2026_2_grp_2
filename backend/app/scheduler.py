"""Planificador (CUS-20): control diario de plazos, abandono y silencio positivo a las 00:30.

Uso: python -m app.scheduler          (proceso permanente)
     python -m app.scheduler --once   (una sola ejecución)
"""

import logging
import sys

from apscheduler.schedulers.blocking import BlockingScheduler

from app.config import ZONA_HORARIA, get_settings
from app.datos.db import get_sessionmaker
from app.main import bus  # noqa: F401 - registra los suscriptores del bus (bitácora y notificación)
from app.negocio.casos_uso.plazos import controlar_plazos
from app.observabilidad.logging import configurar_logging

log = logging.getLogger("simulif.scheduler")


def tarea_plazos() -> None:
    with get_sessionmaker()() as db:
        try:
            controlar_plazos(db)
        except Exception:
            log.exception("Falló el control de plazos")


def main() -> None:
    configurar_logging(get_settings().log_level)
    if "--once" in sys.argv:
        tarea_plazos()
        return
    planificador = BlockingScheduler(timezone=ZONA_HORARIA)
    planificador.add_job(tarea_plazos, "cron", hour=0, minute=30, id="plazos")
    log.info("Planificador iniciado: control de plazos diario a las 00:30")
    tarea_plazos()  # una pasada al arrancar
    planificador.start()


if __name__ == "__main__":
    main()
