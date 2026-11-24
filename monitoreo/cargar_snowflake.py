"""Carga docs/monitoreo.csv y docs/alertas.csv a Snowflake (HOTELS_DB.PROD.MONITOREO / ALERTAS)."""
import argparse
import pandas as pd
from snowflake.connector.pandas_tools import write_pandas
from src.registro import _conexion

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--monitoreo"); ap.add_argument("--alertas"); a = ap.parse_args()
    con = _conexion(); con.cursor().execute("CREATE SCHEMA IF NOT EXISTS HOTELS_DB.PROD"); con.cursor().execute("USE SCHEMA PROD")
    for ruta, tabla in ((a.monitoreo, "MONITOREO"), (a.alertas, "ALERTAS")):
        df = pd.read_csv(ruta); df.columns = [c.upper() for c in df.columns]
        write_pandas(con, df, tabla, auto_create_table=True, overwrite=True); print(tabla, len(df), "filas")
