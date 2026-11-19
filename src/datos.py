import hashlib
import os
import subprocess
from datetime import datetime, timezone
from typing import Dict, Tuple

import pandas as pd
import snowflake.connector
from dotenv import load_dotenv

load_dotenv()

TABLA_ORIGEN = "HOTELS_DB.OBT.OBT_RESERVAS"
TARGET_COL = "is_canceled"


def obtener_conexion_snowflake():
    """Crea una conexión a Snowflake utilizando las variables de entorno."""
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        role=os.getenv("SNOWFLAKE_ROLE", "PSET2_ROLE"),
        warehouse=os.getenv("SNOWFLAKE_WAREHOUSE", "WH_PSET2"),
        database=os.getenv("SNOWFLAKE_DATABASE", "HOTELS_DB"),
        schema=os.getenv("SNOWFLAKE_SCHEMA", "OBT"),
    )


def calcular_hash_dataframe(df: pd.DataFrame) -> str:
    """Calcula un hash SHA-256 determinista del DataFrame para trazabilidad en MLflow."""
    df_ordenado = df.sort_values(by=list(df.columns)).reset_index(drop=True)
    hashes_filas = pd.util.hash_pandas_object(df_ordenado, index=False).values
    return hashlib.sha256(hashes_filas.tobytes()).hexdigest()[:16]


def obtener_commit_git() -> str:
    """Obtiene el hash corto del commit actual de Git."""
    try:
        return (
            subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL)
            .decode("utf-8")
            .strip()
        )
    except Exception:
        return "sin_git"


def cargar_obt_desde_snowflake() -> Tuple[pd.DataFrame, Dict[str, str]]:
    """
    Descarga HOTELS_DB.OBT.OBT_RESERVAS desde Snowflake, normaliza nombres de columnas
    a minúsculas y devuelve el DataFrame junto con los metadatos del snapshot.
    """
    conn = obtener_conexion_snowflake()
    try:
        query = f"SELECT * FROM {TABLA_ORIGEN}"
        df = pd.read_sql(query, conn)
    finally:
        conn.close()

    df.columns = [c.lower() for c in df.columns]

    # Ordenar cronológicamente si existe columna de fecha de llegada para preservar orden temporal
    cols_fecha = [c for c in ["arrival_date", "fecha_llegada", "fecha"] if c in df.columns]
    if cols_fecha:
        df[cols_fecha[0]] = pd.to_datetime(df[cols_fecha[0]])
        df = df.sort_values(by=[cols_fecha[0], "booking_key"] if "booking_key" in df.columns else [cols_fecha[0]]).reset_index(drop=True)

    fecha_corte = str(df[cols_fecha[0]].max().date()) if cols_fecha else datetime.now(timezone.utc).strftime("%Y-%m-%d")

    metadatos = {
        "tabla_origen": TABLA_ORIGEN,
        "filas_totales": str(len(df)),
        "columnas_totales": str(df.shape[1]),
        "fecha_corte_snapshot": fecha_corte,
        "dataset_hash": calcular_hash_dataframe(df),
        "git_commit": obtener_commit_git(),
    }
    return df, metadatos


def dividir_train_test(df: pd.DataFrame) -> Tuple[pd.DataFrame, pd.Series, pd.DataFrame, pd.Series, pd.DataFrame, pd.DataFrame]:
    """
    Divide los datos una sola vez respetando la partición temporal 'conjunto' ('train' vs 'test')
    definida en la OBT (< 2017-01-01 para train, >= 2017-01-01 para test).
    """
    if "conjunto" not in df.columns:
        raise ValueError("La columna 'conjunto' no existe en OBT_RESERVAS.")

    df_train = df[df["conjunto"] == "train"].copy().reset_index(drop=True)
    df_test = df[df["conjunto"] == "test"].copy().reset_index(drop=True)

    y_train = df_train[TARGET_COL].astype(int)
    y_test = df_test[TARGET_COL].astype(int)

    cols_excluir = {
        TARGET_COL,
        "conjunto",
        "booking_key",
        "reservation_status",
        "reservation_status_date",
        "arrival_date",
        "fecha_llegada",
        "fecha",
    }
    feature_cols = [c for c in df.columns if c not in cols_excluir]

    X_train = df_train[feature_cols].copy()
    X_test = df_test[feature_cols].copy()

    return X_train, y_train, X_test, y_test, df_train, df_test