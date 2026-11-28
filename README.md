# Proyecto Final: cancelaciones de reservas hoteleras (PSet 4)

**Demo en video (máx. 7 min):** https://youtu.be/jde8i3aIBAY

Servicio en producción, monitoreo, reentrenamiento y comunicación del modelo del PSet 3 (champion XGBoost, τ = 0,18).
**Métrica de negocio:** opción A del PSet 1 — por reserva intervenida, `cancela × efectividad × ingreso − costo` (ingreso = adr × noches;
efectividad 20 %, costo 10 USD). Ambos valores son **supuestos** hasta que el piloto A/B ([docs/piloto_ab.md](docs/piloto_ab.md)) los mida.

## Estructura
```
notebooks/     01-05 (PSet 3) · 06_simulacion_produccion · 07_analisis_monitoreo
src/           datos.py · pipeline.py (PSet 3, sin cambios) · evaluacion.py · baseline.py · modelo.py · payload.py · simulacion.py · reentrenar.py
api/           main.py · esquemas.py · Dockerfile · requirements.txt
monitoreo/     deriva.py (PSI, KS, χ²) · alertas.py · simular.py · subgrupos.py · cargar_snowflake.py
kestra/        ingesta.yml · produccion_lotes.yml · monitoreo.yml · reentrenamiento.yml · Dockerfile
dbt/ · spark/   PSet 2: capas Bronze/Silver/Gold (dbt) y OBT con validación de joins (Spark)
dashboard/     app.py (Streamlit)
tests/         fixtures/ (modelo real + muestra real) · test_contrato · test_modelo · test_comportamiento · test_deriva · test_subgrupos
scripts/       exportar_muestra.py · secretos_kestra.py
docs/          arquitectura.png · modelo_dimensional.png · PSet4_memo_* (con anexos) · historial/ (memos y pitch de PSet 1–3) · piloto_ab.md · monitoreo.md · decision_despliegue.md · etica_y_retiro.md · cambios.md · trazabilidad.sql · CSV exportados
.github/       workflows/ci.yml · cd.yml
```

## Orden de ejecución (desde cero)
1. `cp .env.example .env` y completar credenciales (no hay contraseñas por defecto). `python scripts/secretos_kestra.py` agrega los secretos de Kestra a `.env`.
2. Entorno: Python 3.14, `pip install -r requirements.txt` y `pip install "protobuf>=6.32.1,<7"`.
3. **Datos (PSet 2): fuente → RAW → BRONZE → SILVER → GOLD → OBT.** Crear el rol/warehouse de Snowflake (`PSET2_ROLE`, `WH_PSET2`) y las variables de `.env`. `docker compose build spark` (imagen `pset2-spark`). En Kestra importar los flujos `hotel_00_setup_raw`, `hotel_01_ingest_raw`, `hotel_02_backfill_raw` y `hotel_03_elt_pipeline` de `kestra/` (el último clona el repo indicado en su variable `repo_url`; apúntala a este repositorio) y ejecutar `hotel_00_setup_raw` y luego `hotel_02_backfill_raw` (carga los 26 meses a RAW con reintentos y, al final, lanza la transformación: `dbt build` sobre `dbt/` → BRONZE, SILVER, GOLD con 79 pruebas, y Spark sobre `spark/` → `OBT.OBT_RESERVAS` con 15 verificaciones de joins). Resultado esperado: RAW 119.390 · BRONZE 119.390 · SILVER 87.230 · GOLD 87.230 · OBT 87.230 filas (el aviso WARNING por *Non Refund* es intencional). Después: `docker compose up -d mlflow-db mlflow`.
4. Modelo registrado: ejecutar los notebooks 01-05 del PSet 3 (Restart + Run All); crea `cancelacion-hoteles-modelo` (v1 `@champion`, v2 `@challenger`).
5. Fixture de pruebas con el modelo real: `python scripts/exportar_muestra.py` (muestra real de 5.000 reservas) y `python tests/fixtures/preparar_fixture.py`.
6. Pruebas: `pytest -q`.
7. `docker compose up -d --build api kestra dashboard`; comprobar `curl localhost:8000/salud` y `curl localhost:8000/modelo`.
8. En Kestra (localhost:8080) importar `kestra/*.yml` (namespace `hoteles`). Ejecutar `produccion_lotes` (8 lotes, deriva inducida en el 6) → `monitoreo` está encadenado a su éxito; si `produccion_lotes` termina en WARNING por un reintento y `monitoreo` no arranca solo, ejecutarlo a mano.
9. Dashboard en `localhost:8501`; exports en `docs/` (predicciones, monitoreo, alertas, deriva_features, reentrenamientos, subgrupos).
10. Reentrenamiento: flujo `reentrenamiento` → revisar `docs/ultimo_reentrenamiento.json` → reanudar para aprobar.
11. Rollback: `python -m src.reentrenar --rollback <versión_previa>` + `POST /admin/recargar` con la cabecera `x-admin-token` (valor de `ADMIN_TOKEN` en `.env`).

Nota de reproducibilidad: al repetir el paso 4 se crean modelos nuevos, con `run_id` distintos a los citados en el memo (champion v1 `4552f166…`, challenger v3 `4f7cf7e1…`); la v3 sale del flujo `reentrenamiento` (paso 10). Las cifras deben ser parecidas, no idénticas.

Prueba rápida sin Snowflake ni MLflow: `MODELO_URI=tests/fixtures/modelo_fixture python -m monitoreo.simular --csv tests/fixtures/muestra.csv --sin-reentrenar`.

## API
`GET /salud` · `GET /modelo` · `POST /predecir` (cuerpo = reservas con los campos conocidos al reservar; la API deriva las 36 columnas del modelo
con las reglas de la OBT, verificadas en `tests/test_contrato.py`). Entradas inválidas → 422. Devuelve probabilidad, umbral, acción
(`OFRECER_INCENTIVO`/`SIN_ACCION`) y motor, y registra cada predicción en `PROD.PREDICCIONES` (o en un JSONL local si Snowflake falla).

## Interruptor de contingencia
`POST /admin/fallback?activo=true` (cabecera `x-admin-token`) fuerza la regla del PSet 3 (*Non Refund* o `lead_time` > 180). También se
activa solo si el modelo no carga o falla al predecir.

## Trazabilidad
`MODELO_VERSION` → `RUN_ID` (MLflow: parámetros, métricas, tags `dataset_hash` y `commit_git`) → snapshot de la OBT (`DATASET_HASH`) → tablas
Gold de PSet 2. Consulta de ejemplo en `docs/trazabilidad.sql`.

## Versiones
El modelo es un pickle de scikit-learn 1.9.1 / XGBoost 3.4.1 / pandas 3.1.1 (Python 3.14); `api/requirements.txt` fija esas versiones. El cliente de MLflow es
`mlflow-skinny==2.17.2` (igual al servidor): el paquete completo exige `pyarrow<18`, sin paquete para Python 3.14.
