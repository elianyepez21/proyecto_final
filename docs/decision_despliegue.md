# Decisión de despliegue: batch vs online

**Decisión: servicio online (API) alimentado por lotes.** La reserva se conoce con semanas de anticipación (mediana de lead time ≈ 56 días;
el 75 % de las reservas se hace con más de 13 días de anticipación) y la acción (ofrecer incentivo, reconfirmar) no es instantánea, por lo que *no* se exige latencia de milisegundos.
Aun así se expone una API porque (1) el equipo de reservas necesita consultar una reserva puntual y (2) el contrato Pydantic y el log por
predicción hacen auditable cada decisión. El procesamiento masivo se hace por lotes (Kestra llama `/predecir` con trozos de 500 reservas).

| Criterio | Batch puro | Online | Elegido |
|---|---|---|---|
| Latencia requerida | horas | ms | ≤ 1 s (sobra) |
| Frecuencia de decisión | diaria | por evento | diaria + consulta puntual |
| Costo operativo | bajo | medio (contenedor siempre arriba) | medio |
| Riesgo | ventana de datos viejos | caída del servicio | mitigado con fallback a la regla del PSet 3 |
| Auditoría por predicción | por archivo | por petición | por petición (`PREDICCIONES`) |

**Se vuelve a batch puro si:** el volumen de consultas puntuales es nulo durante 3 meses o el costo del contenedor supera el beneficio incremental
frente a la regla. **Se vuelve a online estricto si:** el incentivo debe ofrecerse durante el proceso de reserva en la web.

## Reglas de promoción y rollback
- **Promoción:** el challenger (reentrenado con el mismo pipeline e hiperparámetros del champion) pasa a `@champion` solo si, evaluado en el **mismo lote etiquetado**
  que el champion, (a) su utilidad es ≥ 2 % mayor y (b) su PR-AUC no es peor que `PR-AUC_champion − 0,5 × 0,0272` (la desviación de CV del PSet 3). Esa
  desviación evita promover por ruido: en el PSet 3 los dos mejores modelos diferían menos que ella y eran indistinguibles. Además exige **aprobación humana** (tarea `Pause` de Kestra).
- **Rollback:** mover el alias `champion` a la versión previa (`python -m src.reentrenar --rollback <versión>`) y `POST /admin/recargar`; no hay que reconstruir la imagen.
- **El código se despliega solo, el modelo no:** CI/CD publica la imagen etiquetada por commit; el modelo se carga al arrancar desde `models:/cancelacion-hoteles-modelo@champion`.

## Resultado observado: reentrenamiento, promoción rechazada y simulacro de rollback (2026-11-26)
- **Reentrenamiento** (flujo `reentrenamiento` de Kestra, razón: ejercicio demostrativo tras la alerta del lote 6; ventana de 12 meses, evaluado en el lote 8): el challenger (v3) mejora el PR-AUC
  (0,677 vs 0,628) pero la utilidad solo sube 558 USD (+0,29 %), por debajo del 2 % exigido. **La regla decidió no promover**; la persona a cargo rechazó en la pausa de aprobación (ejecución cancelada)
  y el champion siguió en v1. Es un único lote de evaluación, por lo que ni siquiera la mejora de PR-AUC es evidencia fuerte. Registro: `docs/reentrenamientos.csv`.
- **Simulacro de rollback** (para demostrar el procedimiento, no por una falla real): `--promover 3` + `POST /admin/recargar` → `/modelo` mostró versión 3 (run `4f7cf7e1…`);
  `--rollback 1` + `POST /admin/recargar` → versión 1 (run `4552f166…`). Sin reconstruir la imagen ni reiniciar el contenedor. Se confirmó que el champion final es la v1.
- **Fallback:** `POST /admin/fallback?activo=true` → `/salud` pasó a `degradado` con `fallback_activo: true`; con `activo=false` volvió a `ok`.
- **Trazabilidad:** desde una fila de `PROD.PREDICCIONES` (lote L06) se llega a `modelo_version`, `run_id`, `dataset_hash` y, por `ID_EXTERNO = BOOKING_KEY`, a la reserva de origen en la OBT (`docs/trazabilidad.sql`).
