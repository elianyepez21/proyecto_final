"""Desempeño por subgrupo (ética): PR-AUC, recall, tasa de ofertas y utilidad por hotel, tipo de cliente, tipo de depósito,
segmento de mercado, país (top 10) y rango de lead time. Marca los subgrupos que incumplen el criterio de
docs/etica_y_retiro.md (recall 15 puntos bajo el global, o tasa de ofertas < 50 % o > 150 % de la global; n >= 300).

Uso: python -m monitoreo.subgrupos --csv tests/fixtures/muestra.csv   (o sin --csv: Snowflake) --salida docs/subgrupos.csv"""
import argparse

import mlflow
import numpy as np
import pandas as pd

from src import config
from src.evaluacion import ingreso_reserva, metricas_lote
from src.modelo import columnas_firma

N_MIN = 300


def desempeno_por_subgrupo(df: pd.DataFrame, proba: np.ndarray, umbral: float) -> pd.DataFrame:
    d = df.copy(); d["_p"] = proba; d["_ing"] = ingreso_reserva(d)
    d["rango_lead_time"] = pd.cut(d["lead_time"], [-1, 30, 90, 180, 10_000], labels=["0-30", "31-90", "91-180", ">180"])
    top_paises = d["pais_codigo"].value_counts().head(10).index
    d["pais_top10"] = d["pais_codigo"].where(d["pais_codigo"].isin(top_paises), "OTROS")
    glob = metricas_lote(d[config.COL_OBJETIVO], d["_p"], umbral, d["_ing"])
    filas = []
    for dim in ("hotel_nombre", "tipo_cliente", "tipo_deposito", "segmento_mercado", "pais_top10", "rango_lead_time"):
        for val, g in d.groupby(dim, observed=True):
            if len(g) < 30 or g[config.COL_OBJETIVO].nunique() < 2:
                continue
            m = metricas_lote(g[config.COL_OBJETIVO], g["_p"], umbral, g["_ing"])
            tasa_rel = m["tasa_positivos_predichos"] / max(glob["tasa_positivos_predichos"], 1e-9)
            alerta = len(g) >= N_MIN and (m["recall"] < glob["recall"] - 0.15 or tasa_rel < 0.5 or tasa_rel > 1.5)
            filas.append(dict(dimension=dim, subgrupo=str(val), n=len(g), tasa_cancelacion=m["tasa_cancelacion_real"],
                              pr_auc=m["pr_auc"], recall=m["recall"], precision=m["precision"],
                              tasa_ofertas=m["tasa_positivos_predichos"], tasa_ofertas_relativa=tasa_rel,
                              utilidad_usd=m["utilidad_usd"], utilidad_por_reserva=m["utilidad_usd"] / len(g),
                              incumple_criterio=bool(alerta)))
    return pd.DataFrame(filas)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--csv"); ap.add_argument("--salida", default="docs/subgrupos.csv")
    a = ap.parse_args()
    if a.csv:
        df = pd.read_csv(a.csv, parse_dates=[config.COL_FECHA])
    else:
        from src.datos import cargar_obt_desde_snowflake
        df, _ = cargar_obt_desde_snowflake()
    test = df[df["conjunto"] != "train"].reset_index(drop=True)
    uri = config.MODELO_URI
    umbral = config.UMBRAL_DEFAULT
    if uri.startswith("models:/"):
        mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
        mv = mlflow.MlflowClient().get_model_version_by_alias(config.NOMBRE_MODELO, config.ALIAS_CHAMPION)
        umbral = float(mlflow.get_run(mv.run_id).data.metrics.get("umbral_negocio", umbral))
    modelo = mlflow.sklearn.load_model(uri)
    res = desempeno_por_subgrupo(test, modelo.predict_proba(test[columnas_firma(uri)])[:, 1], umbral)
    res.to_csv(a.salida, index=False)
    print(res.round(3).to_string()); print("Subgrupos que incumplen el criterio:", int(res["incumple_criterio"].sum()))
