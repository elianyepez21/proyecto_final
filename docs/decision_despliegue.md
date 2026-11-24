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
