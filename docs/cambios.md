# Cambios respecto a PSet 1–3 (qué se corrigió y por qué)

> Las retroalimentaciones de PSet 2 y PSet 3 aún no están disponibles; se agregan aquí cuando lleguen. La del PSet 1 es literal.

| # | Documento | Observación / hallazgo | Corrección o decisión nueva | Dónde |
|---|---|---|---|---|
| 1 | PSet 1 (profesor) | «Viabilidad de negocio (9): Incluye en esta sección cómo validarás el impacto económico frente al proceso actual mediante un piloto A/B. La simulación con los datos de prueba no demuestra el efecto de la intervención.» | Se agrega un piloto A/B en dos etapas (efecto de la intervención y modelo vs regla actual) con tamaño de muestra, regla de decisión y salvaguardas. Toda cifra de utilidad se presenta como condicional a efectividad 20 % y costo 10 USD, con sensibilidad. | `docs/piloto_ab.md`, memo (negocio), presentación |
| 2 | PSet 1 y 2 | Cifras de cancelación (37 %, 16,7 M) calculadas con datos crudos con 26,8 % de duplicados | Se usan las cifras de la OBT limpia: 87.230 reservas, 27,5 % de cancelación (Train 25,0 %, Test 31,9 %) | memo, presentación |
| 3 | PSet 3 | `commit_git = sin_git` en las corridas: sin trazabilidad al código | Repositorio con commits antes de ejecutar; las 103 corridas llevan `commit_git`; la API registra `run_id` y `dataset_hash` por predicción | MLflow, `docs/corridas.csv` |
| 4 | PSet 3 | Utilidad con montos fijos (+65/−18/−110) que no usaba el ingreso de la reserva ni la métrica del PSet 1 | Opción A del PSet 1: `y × efectividad × ingreso − costo` (ingreso = adr × noches); τ recalculado = 0,18; sensibilidad 10/20/30 % × 5/10/20 USD | `src/evaluacion.py`, notebook 05 |
| 5 | PSet 3 | El tuning se presentó como mejora aunque era menor que la variación entre pliegues | Se declara que ningún modelo mejora de forma real (0,006–0,009 vs desviación 0,022–0,031); el ganador se elige por desempate, no por victoria | memo PSet 3 y PSet 4 |
| 6 | PSet 3 | No había prueba de no fuga ni evidencia de que las variables derivadas aportaran | Pruebas A/B/C de fuga y ablación (solo `log_lead_time` ayuda, y solo al modelo lineal) | notebook 02, `docs/ablacion_features.csv` |
| 7 | PSet 3 | La prueba con LLM se descartaba sin ejecutarla | Prueba real con Gemini (nivel gratuito), 100 reservas: PR-AUC 0,354, 3,5 s por reserva | notebook 03 |
| 8 | PSet 3 | Memo de 7 páginas (máximo 6) y cifras que no coincidían con el código (hiperparámetros, suavizado «+1» del ratio, matriz de utilidad) | Memo reescrito (5 páginas) a partir de `corridas.csv` y del código real | `docs/PSet3_memo_*.pdf` |
| 9 | PSet 3 | Contraseña por defecto de Postgres/MLflow en docker-compose | Variables obligatorias en `.env` | `docker-compose.yml` |
| 10 | PSet 3 | Cliente MLflow 3.x contra servidor 2.17.2: `log_model` fallaba (404) | `mlflow-skinny==2.17.2` + protobuf ≥ 6.32.1 (el conector de Snowflake) y versiones fijadas | `requirements.txt`, `api/requirements.txt` |
| 11 | PSet 3 | `log_model` sin firma ni ejemplo de entrada | Firma de 36 columnas y ejemplo guardados; la API valida y deriva esas columnas | notebook 05, `api/esquemas.py` |
| 12 | PSet 4 (código previo) | Flujos de Kestra con YAML inválido (descripciones y `curl` sin comillas); esquema de la API supuesto, no el de la OBT; fixture sintético | YAML validado; esquema de la API = columnas reales con reglas de derivación probadas contra la OBT; pruebas con el **modelo real** y una muestra real de 5.000 reservas | `kestra/`, `api/`, `tests/` |
| 13 | PSet 4 | PSI de `pais_codigo` inflado por alta cardinalidad; PSI crítico 0,25 alertaba en meses sanos | PSI agrupa las 10 categorías principales + «OTRAS»; PSI vs lote anterior para cambios bruscos; crítico vs Train = 1,00 con justificación | `monitoreo/`, `docs/monitoreo.md` |
| 14 | PSet 4 | La primera simulación mostró PSI crítico en meses sin deriva inducida (L07, L08) | Se documenta que el PSI no decide por sí solo: reentrenar exige además PR-AUC bajo el piso durante 2 lotes; el PSI crítico dispara investigación | `docs/monitoreo.md` |
| 15 | PSet 4 | El log de predicciones caía siempre al archivo local: `executemany` de Snowflake exige `INSERT … VALUES` (usé `INSERT … SELECT PARSE_JSON`) y faltaba el esquema `PROD` | `ENTRADA` como texto JSON, `INSERT … VALUES`, esquema creado; 31.633 predicciones registradas en Snowflake | `src/registro.py` |
| 16 | PSet 4 | `get_model_info` del cliente MLflow 2.17 no resuelve alias (`@champion`) y la API quedaba en modo degradado | El alias se traduce a la versión concreta antes de leer firma y cargar el modelo | `api/main.py`, `src/modelo.py` |
| 17 | PSet 4 | La latencia del sistema incluía los chequeos de salud de Docker (mediana de 1 ms irreal) | Solo se mide `/predecir` | `api/main.py` |
| 18 | PSet 4 | El panel decía que el costo de 10 USD venía de PSet 1; es un supuesto propio | El panel y los documentos lo declaran como supuesto propio | `dashboard/app.py`, `docs/piloto_ab.md` |
| 19 | PSet 4 | El criterio de subgrupos marcó 2 falsos positivos (`Contract`, `Offline TA/TO`) y no marcó a `Direct` ni `Complementary` | Se reporta la limitación sin cambiar el criterio a posteriori y se listan las preocupaciones reales | `docs/etica_y_retiro.md` |

