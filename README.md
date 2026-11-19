# PSet 3: Experimentación, Tracking y Selección del Modelo (Cancelaciones de Reservas de Hotel)

Pipeline reproducible **Snowflake (`OBT_RESERVAS`) → Features sin fuga → TimeSeriesSplit → Baselines y Candidatos → Optuna Tuning → MLflow Model Registry (`@champion` / `@challenger`)**.
Proyecto: predecir si una reserva de hotel se cancelará y optimizar el umbral de decisión financiera (dataset *Hotel Booking Demand*).

## ¿Qué hace cada pieza?
| Pieza | Responsabilidad | Dónde está |
|---|---|---|
| **Snowflake** | Origen de la One Big Table (`HOTELS_DB.OBT.OBT_RESERVAS`) generada en PSet 2 | `src/datos.py` |
| **Pipeline ML** | Partición temporal (`Train` / `Test`), generación de features sin fuga e imputación/escalado | `src/` |
| **Notebooks** | EDA, diseño de features, baselines/candidatos, tuning bayesiano y selección final | `notebooks/` |
| **MLflow + Postgres** | Servidor de tracking de 176 corridas, métricas, artefactos y Model Registry | `docker-compose.yml` |
| **Evidencias** | Exportación completa de corridas (`corridas.csv`) y memo técnico ejecutivo | `docs/` |

## Requisitos
- Docker Desktop (con Docker Compose v2) y 4 GB de RAM libres.
- Python 3.10+ para crear el entorno virtual local (`.venv`).
- Cuenta de Snowflake con la tabla `HOTELS_DB.OBT.OBT_RESERVAS` poblada desde PSet 2.

## Puesta en marcha (paso a paso)

### 1. Configurar credenciales (nunca se suben al repo)
```bash
cp .env.example .env            # completa SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, SNOWFLAKE_PASSWORD, SNOWFLAKE_ROLE, SNOWFLAKE_WAREHOUSE, SNOWFLAKE_DATABASE y SNOWFLAKE_SCHEMA
```
`SNOWFLAKE_ACCOUNT` es el identificador sin `.snowflakecomputing.com` (por ejemplo `xy12345.us-east-1`). La prueba del LLM del notebook 03 usa Gemini con el nivel gratuito de Google AI Studio: crea una clave en aistudio.google.com y complétala en `GEMINI_API_KEY` (no requiere tarjeta).

### 2. Levantar la infraestructura de tracking (MLflow + Postgres)
```bash
docker compose up -d            # levanta MLflow en http://localhost:5000 y PostgreSQL con volumen persistente
```
Entra a MLflow en http://localhost:5000 para verificar que la interfaz web y el Model Registry estén activos.

### 3. Preparar el entorno virtual de Python
```bash
python -m venv .venv
source .venv/bin/activate       # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 4. Ejecutar los notebooks en orden
Abre los notebooks en VS Code o Jupyter seleccionando el kernel `.venv` y ejecútalos secuencialmente (`Restart` → `Run All`):

1. **`notebooks/01_eda.ipynb`**: Inspección de tipos, nulos, desbalance del target (`is_canceled`), detección de atípicos con IQR y Z-score ($\ge 3$), matriz de correlación Spearman y análisis de deriva temporal.
2. **`notebooks/02_features.ipynb`**: Diseño y validación de 5 features derivadas sin *data leakage* (`log_lead_time`, `ratio_cancelacion_previa`, `adr_por_huesped`, `ratio_noches_fin_semana`, `noches_total`) encapsuladas en `src/pipeline.py`.
3. **`notebooks/03_baseline_candidatos.ipynb`**: Comparación con `TimeSeriesSplit (k=5)` de 2 líneas base (`DummyClassifier` y `ReglaNegocioBaseline`) y 5 familias de modelos (`LogisticRegression`, `RandomForest`, `XGBoost`, `LightGBM`, `MLPClassifier`), más prueba experimental de *prompting* con LLM.
4. **`notebooks/04_tuning.ipynb`**: Optimización bayesiana con Optuna (TPE) para los 3 mejores candidatos (`XGBoost`, `LightGBM`, `RandomForest`), registrando 30 configuraciones como corridas hijas (`nested=True`) dentro de 3 corridas padre.
5. **`notebooks/05_seleccion.ipynb`**: Optimización de umbral financiero ($\tau = 0.18$), evaluación única sobre `Test` de `@champion` (`XGBoost`, `PR-AUC = 0.6492`) y `@challenger` (`LightGBM`, `PR-AUC = 0.6488`), registro en `models:/cancelacion-hoteles-modelo@champion`, prueba limpia de reproducibilidad y exportación de `docs/corridas.csv`.

### 5. Verificar resultados en MLflow y repositorio
- En http://localhost:5000 → **Experiments → `cancelacion_hoteles_pset3`**: deben figurar las 176 corridas con parámetros, hash SHA-256 del dataset, métricas y artefactos.
- En http://localhost:5000 → **Models → `cancelacion-hoteles-modelo`**: deben aparecer la **Version 1** (`@champion`) y **Version 2** (`@challenger`).
- En local: `docs/corridas.csv` contiene la exportación tabular de las 176 corridas mediante `mlflow.search_runs()`.

## Estructura
```text
pset_3/
├── docker-compose.yml               MLflow Server + PostgreSQL
├── .env.example                     plantilla de variables de entorno sin secretos
├── requirements.txt                 dependencias del entorno virtual
├── README.md                        guía de reproducción del proyecto
├── notebooks/
│   ├── 01_eda.ipynb                 análisis exploratorio, outliers (IQR/Z-score) y Spearman
│   ├── 02_features.ipynb            validación de features derivadas sin fuga de datos
│   ├── 03_baseline_candidatos.ipynb 2 baselines + 5 familias de modelos + evaluación LLM
│   ├── 04_tuning.ipynb              ajuste bayesiano con Optuna (3 modelos x 30 nested runs)
│   └── 05_seleccion.ipynb           evaluación única en Test, umbral financiero y Model Registry
├── src/
│   ├── datos.py                     conexión a Snowflake, hash SHA-256 y partición Train/Test
│   └── pipeline.py                  GeneradorFeaturesReserva y ColumnTransformer sin fuga
└── docs/
    ├── corridas.csv                 exportación de las 176 corridas registradas en MLflow
    └── PSet3_memo_Andino_Yepez.pdf  documento técnico ejecutivo (máx. 6 páginas)
```

## Seguridad
`.env`, `.venv/`, `mlruns/`, `pgdata/` y `modelos/` están excluidos en `.gitignore`. El repositorio solo contiene `.env.example` sin credenciales. Si subes una contraseña por error, cámbiala en Snowflake de inmediato.

## Limitaciones conocidas
Ver la sección 8 del documento técnico `docs/PSet3_memo_Andino_Yepez.pdf` (deriva temporal *prior shift* entre `Train` y `Test` y ausencia de variables macroeconómicas o precios de la competencia en tiempo real).