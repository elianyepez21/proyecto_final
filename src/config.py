"""Configuración central (todo por variables de entorno; sin secretos en el código)."""
import os

NOMBRE_MODELO = os.getenv("NOMBRE_MODELO", "cancelacion-hoteles-modelo")
ALIAS_CHAMPION = os.getenv("ALIAS_CHAMPION", "champion")
ALIAS_CHALLENGER = os.getenv("ALIAS_CHALLENGER", "challenger")
MODELO_URI = os.getenv("MODELO_URI", f"models:/{NOMBRE_MODELO}@{ALIAS_CHAMPION}")
MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
EXPERIMENTO = os.getenv("EXPERIMENTO", "cancelacion_hoteles_pset3")
EXPERIMENTO_PROD = os.getenv("EXPERIMENTO_PROD", "cancelacion_hoteles_produccion")

COL_OBJETIVO = "is_canceled"
COL_FECHA = "fecha"          # fecha de llegada en la OBT

# --- Umbral de decisión del PSet 3 (maximiza la utilidad en la CV temporal de Train).
# Se sobreescribe con la métrica `umbral_negocio` del run del modelo registrado.
UMBRAL_DEFAULT = float(os.getenv("UMBRAL_DEFAULT", "0.18"))

# --- Métrica de negocio (opción A del PSet 1, la misma del PSet 3):
# utilidad por reserva intervenida = y * EFECTIVIDAD * ingreso - COSTO, con ingreso = adr * noches.
# EFECTIVIDAD: escenario central 20 % (escenarios 10/20/30 % del PSet 1). COSTO: SUPUESTO declarado del PSet 3.
# Ambos son supuestos hasta que el piloto A/B (docs/piloto_ab.md) los mida.
EFECTIVIDAD = float(os.getenv("EFECTIVIDAD", "0.20"))
COSTO_INTERVENCION = float(os.getenv("COSTO_INTERVENCION", "10.0"))

# --- Referencia de validación cruzada del PSet 3 (champion XGBoost ajustado, TimeSeriesSplit k=5)
CV_MEDIA = 0.6122
CV_STD = 0.0272

# --- Variables vigiladas por deriva (se excluyen las de calendario: crecen con el tiempo por construcción)
FEATURES_NUM_DERIVA = ["lead_time", "adr", "noches_total", "huespedes_total", "cancelaciones_previas",
                       "reservas_previas_no_canceladas", "dias_lista_espera", "agent_id", "ingreso_estimado"]
FEATURES_CAT_DERIVA = ["hotel_nombre", "segmento_mercado", "canal_distribucion", "pais_codigo", "tipo_cliente",
                       "tipo_deposito", "tipo_habitacion_reservada", "plan_comida"]

# --- Fallback
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")          # vacío => endpoint admin deshabilitado
FALLBACK_FORZADO = os.getenv("FALLBACK_FORZADO", "0") == "1"

# --- Snowflake (log de predicciones y monitoreo)
SNOWFLAKE_SCHEMA_PROD = os.getenv("SNOWFLAKE_SCHEMA_PROD", "PROD")
TABLA_PREDICCIONES = "PREDICCIONES"
TABLA_MONITOREO = "MONITOREO"
LOG_LOCAL = os.getenv("LOG_LOCAL", "/tmp/predicciones_local.jsonl")
