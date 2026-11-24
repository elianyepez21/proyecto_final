"""Registro de predicciones en Snowflake (PREDICCIONES). Si Snowflake no está configurado o falla,
escribe en un JSONL local para no perder trazabilidad ni bloquear la respuesta."""
import json
import os
from datetime import datetime, timezone
from typing import List

from src import config

DDL_PREDICCIONES = f"""
CREATE TABLE IF NOT EXISTS {config.TABLA_PREDICCIONES} (
  PREDICCION_ID VARCHAR, TS_UTC TIMESTAMP_NTZ, ID_EXTERNO VARCHAR, LOTE_ID VARCHAR,
  MODELO_NOMBRE VARCHAR, MODELO_VERSION VARCHAR, RUN_ID VARCHAR, DATASET_HASH VARCHAR,
  MOTOR VARCHAR, PROBABILIDAD FLOAT, UMBRAL FLOAT, ACCION VARCHAR, ENTRADA VARIANT
)"""


def _conexion():
    import snowflake.connector
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"], user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"], role=os.getenv("SNOWFLAKE_ROLE"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE"), database=os.getenv("SNOWFLAKE_DATABASE", "HOTELS_DB"),
        schema=config.SNOWFLAKE_SCHEMA_PROD,
    )


def registrar(filas: List[dict]) -> str:
    """Devuelve 'snowflake' o 'local' según el destino que funcionó."""
    ahora = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    for f in filas:
        f.setdefault("ts_utc", ahora)
    if os.getenv("SNOWFLAKE_ACCOUNT") and os.getenv("REGISTRO_SNOWFLAKE", "1") == "1":
        try:
            con = _conexion()
            cur = con.cursor()
            cur.execute(DDL_PREDICCIONES)
            cur.executemany(
                f"INSERT INTO {config.TABLA_PREDICCIONES} (PREDICCION_ID,TS_UTC,ID_EXTERNO,LOTE_ID,MODELO_NOMBRE,"
                "MODELO_VERSION,RUN_ID,DATASET_HASH,MOTOR,PROBABILIDAD,UMBRAL,ACCION,ENTRADA) "
                "SELECT %s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,PARSE_JSON(%s)",
                [(f["prediccion_id"], f["ts_utc"], f.get("id_externo"), f.get("lote_id"), f["modelo_nombre"],
                  f["modelo_version"], f["run_id"], f.get("dataset_hash"), f["motor"], f["probabilidad"],
                  f["umbral"], f["accion"], json.dumps(f["entrada"], default=str)) for f in filas])
            con.close()
            return "snowflake"
        except Exception as e:  # noqa: BLE001 - nunca bloquear la predicción por el log
            print(f"[registro] Snowflake falló ({e}); se guarda en local")
    with open(config.LOG_LOCAL, "a", encoding="utf-8") as fh:
        for f in filas:
            fh.write(json.dumps(f, default=str) + "\n")
    return "local"
