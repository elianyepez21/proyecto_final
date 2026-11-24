# Monitoreo: métricas, umbrales y justificación

Referencia de datos = **Train (llegadas hasta 2016-12-31)**. Los lotes de producción son los 8 meses de Test (2017-01 a 2017-08);
el lote 6 lleva **deriva inducida e intencional** (no es un fenómeno real): lead_time ×1,8, adr +35 % con 12 % faltante, 8 % de países
desconocidos, +20 puntos de segmento *Online TA* y 30 % de las cancelaciones de lead_time alto pasan a no cancelar (deriva de concepto).

| Familia | Métrica | Umbral advertencia / crítico | Acción y responsable |
|---|---|---|---|
| Sistema | latencia p95, tasa de error | 300 ms / 1 s · 1 % / 5 % | revisar contenedor; fallback si persiste (MLOps) |
| Modelo | PR-AUC del lote vs CV del PSet 3 (media 0,6122, desv. 0,0272) | < media−2σ = 0,558 / < media−3σ = 0,531 | N=2 lotes seguidos bajo el piso → reentrenar (Ciencia de datos) |
| Modelo | tasa de positivos predichos vs la de Train | Δ 0,10 / 0,20 | posible deriva de datos o de predicción |
| Negocio | utilidad del modelo − utilidad de la regla | ≤ 0 / ≤ −1 USD | si el modelo rinde menos que la regla → fallback (Producto) |
| Datos | PSI por variable vs Train (+ KS numéricas, χ² categóricas) | PSI 0,25 / 1,00 | revisar variable; reentrenar si persiste |
| Datos | PSI máximo vs el lote anterior | 0,25 / 0,50 | cambio brusco → revisar ingesta (Ingeniería de datos) |
| Datos | % faltantes · % fuera de rango · % categorías no vistas | 5 %/15 % · — · 2 %/10 % | revisar catálogos y OBT |

## Por qué el PSI crítico vs Train es 1,00 y no 0,25
Con datos reales, `adr` y `pais_codigo` ya superan PSI 0,25 frente a Train **en meses sanos**: hay estacionalidad (precios de verano) y
alza de precios entre 2015-16 y 2017. Un umbral crítico de 0,25 alertaría todos los meses y se ignoraría (fatiga de alertas). Por eso: (1) el PSI vs
Train es informativo (advertencia desde 0,25) y crítico desde 1,00; (2) el **cambio brusco** se detecta con el PSI contra el lote anterior (0,25/0,50), que
es estable mes a mes; (3) las variables de alta cardinalidad (país) se agrupan en las 10 categorías más frecuentes + «OTRAS» para que el ruido de
muestreo no infle el PSI. Las variables de calendario (año, mes, …) no se vigilan: cambian por construcción con el tiempo.
> Los umbrales se fijaron con reglas estándar de scoring (0,10 / 0,25 / 0,50) y se ajustaron por lo anterior; **no** se afinaron para que el lote inducido destaque.
> Se verificó con la muestra de 3.000 reservas (lotes de 375); se re-verifica con los 8 lotes completos (≈ 3.950 reservas cada uno) antes de entregar.

## Cómo se une todo
`produccion_lotes` (Kestra) → API `/predecir` (log en `PROD.PREDICCIONES`) → `monitoreo.simular` calcula métricas y deriva → `monitoreo` (Kestra)
carga `MONITOREO` y `ALERTAS` en Snowflake → dashboard (`dashboard/app.py`) lee los CSV de `docs/`.
