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
| Datos | PSI por variable vs Train (+ KS numéricas, χ² categóricas) | PSI 0,25 / 1,00 | investigar la variable; reentrenar solo si además el PR-AUC cae bajo el piso (ver «Resultado de la simulación») |
| Datos | PSI máximo vs el lote anterior | 0,25 / 0,50 | cambio brusco → revisar ingesta (Ingeniería de datos) |
| Datos | % faltantes · % fuera de rango · % categorías no vistas | 5 %/15 % · — · 2 %/10 % | revisar catálogos y OBT |

## Por qué el PSI crítico vs Train es 1,00 y no 0,25
Con datos reales, `adr` y `pais_codigo` ya superan PSI 0,25 frente a Train **en meses sanos**: hay estacionalidad (precios de verano) y
alza de precios entre 2015-16 y 2017. Un umbral crítico de 0,25 alertaría todos los meses y se ignoraría (fatiga de alertas). Por eso: (1) el PSI vs
Train es informativo (advertencia desde 0,25) y crítico desde 1,00; (2) el **cambio brusco** se detecta con el PSI contra el lote anterior (0,25/0,50), que
es estable mes a mes; (3) las variables de alta cardinalidad (país) se agrupan en las 10 categorías más frecuentes + «OTRAS» para que el ruido de
muestreo no infle el PSI. Las variables de calendario (año, mes, …) no se vigilan: cambian por construcción con el tiempo.
> Los umbrales se fijaron con reglas estándar de scoring (0,10 / 0,25 / 0,50) y se ajustaron por lo anterior; **no** se afinaron para que el lote inducido destaque.

## Resultado de la simulación (8 lotes de ≈ 3.954 reservas, ejecutada desde Kestra; 31.633 predicciones en `PROD.PREDICCIONES`)
| Lote | PR-AUC | PSI máx. vs Train (variable) | Alertas |
|---|---|---|---|
| L01 | 0,645 | 0,45 (adr) | 1 advertencia |
| L02 | 0,606 | 0,29 (adr) | 1 advertencia |
| L03 | 0,612 | 0,12 (país) | 1 advertencia (cambio brusco vs lote anterior, PSI 0,35) |
| L04 | 0,711 | 0,25 (adr) | 1 advertencia |
| L05 | 0,669 | 0,37 (adr) | 1 advertencia |
| **L06 (deriva inducida)** | **0,496** | **2,59 (adr)** | **3 críticas + 1 advertencia** |
| L07 | 0,636 | 1,44 (adr) | 2 críticas + 1 advertencia |
| L08 | 0,628 | 1,81 (adr) | 1 crítica + 1 advertencia |

Total: 14 alertas (6 críticas). Lo que se observa:
- **El lote 6 se detecta por tres vías independientes**: PSI de datos (2,59 vs crítico 1,00), cambio brusco contra el lote anterior (0,97 vs 0,50) y caída del PR-AUC bajo el piso de 0,531
  (z = −4,3 respecto a la validación cruzada: deriva de concepto). Además sube 15 puntos la tasa de positivos predichos.
- **Hay falsas alarmas críticas de datos en lotes sin deriva inducida (L07 y L08)**: el PSI de `adr` supera 1,00 porque en verano suben las tarifas y 2017 tiene precios más altos que Train.
  El PR-AUC de esos lotes es normal (0,636 y 0,628, sobre el piso), así que **reentrenar no estaba justificado**. Conclusión: el PSI por sí solo no decide un reentrenamiento.
  La regla efectiva es: *PSI crítico → investigar; reentrenar cuando el PR-AUC cae bajo el piso durante N = 2 lotes seguidos* (o por calendario trimestral). Solo L06 estuvo bajo el piso, por eso la simulación no reentrenó sola.
- La advertencia de PSI (> 0,25) aparece en los lotes 1 a 5 aun siendo meses sanos: es ruido estacional, no un problema. Se mantiene como advertencia informativa, no como llamado a actuar.
- El PSI contra el lote anterior en L07 (1,16) se debe en parte a que el lote anterior (L06) estaba manipulado; en producción real no ocurre ese salto artificial.
- **Latencia:** la p95 observada fue ≈ 4,4 s por petición de 500 reservas (≈ 9 ms por reserva); el umbral de 300 ms / 1 s del cuadro aplica a peticiones individuales (1 a pocas reservas), no a los lotes de la simulación. El contador de latencia solo cuenta `/predecir`
  (antes incluía los chequeos de salud de Docker, que diluían la mediana).

## Cómo se une todo
`produccion_lotes` (Kestra) → API `/predecir` (log en `PROD.PREDICCIONES`) → `monitoreo.simular` calcula métricas y deriva → `monitoreo` (Kestra)
carga `MONITOREO` y `ALERTAS` en Snowflake → dashboard (`dashboard/app.py`) lee los CSV de `docs/`.

## Diagnóstico y acción según entradas y desempeño (sección 6.2 de la guía)
| Entradas | Desempeño | Diagnóstico | Acción en este proyecto | Observado |
|---|---|---|---|---|
| Cambian (PSI > 0,25) | Se mantiene (PR-AUC sobre el piso 0,558) | Deriva de datos sin impacto | Investigar la variable; **no** reentrenar | L01–L05, L07, L08 (estacionalidad de adr) |
| Cambian (PSI crítico, cambio brusco) | Cae (PR-AUC bajo 0,531) | Deriva de datos con impacto | Reentrenar con aprobación humana | L06 |
| Estables | Cae | Deriva conceptual | Reentrenar y revisar el objetivo/regla de negocio | No apareció aislada; L06 mezcla ambas (z = −4,3 respecto de la CV) |
