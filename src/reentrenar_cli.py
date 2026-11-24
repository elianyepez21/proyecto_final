"""CLI para Kestra: ventana = últimos N meses etiquetados ANTES del último lote; evalúa en el último lote etiquetado."""
import argparse
import json

import pandas as pd

from src import config
from src.datos import cargar_obt_desde_snowflake
from src.reentrenar import reentrenar
from src.simulacion import partir_en_lotes

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--razon", required=True); ap.add_argument("--ventana-meses", type=int, default=12)
    ap.add_argument("--lotes", type=int, default=8); ap.add_argument("--salida", default="docs/ultimo_reentrenamiento.json")
    a = ap.parse_args()
    df, _ = cargar_obt_desde_snowflake()
    train, test = df[df["conjunto"] == "train"], df[df["conjunto"] != "train"]
    lotes = partir_en_lotes(test, a.lotes)
    ultimo, previos = lotes[-1], pd.concat([train] + lotes[:-1], ignore_index=True)
    corte = pd.to_datetime(previos[config.COL_FECHA]).max() - pd.DateOffset(months=a.ventana_meses)
    ventana = previos[pd.to_datetime(previos[config.COL_FECHA]) >= corte]   # ventana deslizante (ver docs)
    res = reentrenar(ventana, ultimo, a.razon)
    json.dump(res, open(a.salida, "w"), indent=2, default=str); print(json.dumps(res["decision"]))
