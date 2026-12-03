## Qué cambia
<!-- Resumen y RF / CUS relacionados (ej. CUS-04, RF-305) -->

## Checklist de revisión
- [ ] **Legibilidad:** nombres claros, funciones cortas, sin código muerto
- [ ] **Robustez:** valida entradas, maneja errores y respeta la máquina de estados
- [ ] **Pruebas:** unitarias (AAA, casos felices, negativos y límites) y, si toca BD o API, de integración
- [ ] **Seguridad:** RBAC y propiedad verificados, sin secretos ni datos personales en logs
- [ ] CI en verde (ruff, mypy, pytest, build del frontend)
- [ ] Eventos de bitácora/auditoría registrados si corresponde
