"""Simulación de producción por lotes + monitoreo + disparador de reentrenamiento.

Uso real (Snowflake + MLflow):  python -m monitoreo.simular --lotes 8 --lote-deriva 6
Uso offline (prueba/CI):         python -m monitoreo.simular --csv tests/fixtures/muestra.csv --sin-reentrenar
Salidas en docs/: predicciones.csv, monitoreo.csv, alertas.csv, deriva_features.csv, reentrenamientos.csv."""
import argparse
import time
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd

from monitoreo.alertas import evaluar_alertas
from monitoreo.deriva import calidad_datos, concept_drift, deriva_por_feature
from src import config
from src.baseline import UMBRAL_REGLA, score_regla_negocio
from src.evaluacion import ingreso_reserva, metricas_lote, utilidad_neta, utilidad_no_hacer_nada
from src.modelo import columnas_firma
from src.simulacion import inducir_deriva, partir_en_lotes

# Referencia del PSet 3 (champion XGBoost ajustado, TimeSeriesSplit k=5): media 0.6122, desviación 0.0272
CV_MEDIA, CV_STD = config.CV_MEDIA, config.CV_STD
PISO, CRITICO = CV_MEDIA - 2 * CV_STD, CV_MEDIA - 3 * CV_STD
N_LOTES_REENTRENAR = 2   # criterio: PR-AUC < piso durante N lotes consecutivos


def cargar_datos(csv: str = None):
    """Con --csv usa la muestra REAL exportada de la OBT (columna `conjunto` original); sin él, Snowflake."""
    if csv:
        return pd.read_csv(csv, parse_dates=[config.COL_FECHA]), {"dataset_hash": "muestra_csv"}
    from src.datos import cargar_obt_desde_snowflake
    return cargar_obt_desde_snowflake()


def predecir_por_api(url: str, lote: pd.DataFrame, lote_id: str) -> np.ndarray:
    """Envía el lote a la API en trozos de 500 reservas; la API valida (Pydantic), predice, aplica el umbral y registra."""
    import requests
    from src.payload import lote_a_payloads
    proba = []
    for trozo in lote_a_payloads(lote, 500):
        r = requests.post(f"{url.rstrip('/')}/predecir", params={"lote_id": lote_id}, json={"reservas": trozo}, timeout=120)
        r.raise_for_status()
        proba += [p["probabilidad_cancelacion"] for p in r.json()["predicciones"]]
    return np.array(proba)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv"); ap.add_argument("--lotes", type=int, default=8)
    ap.add_argument("--lote-deriva", type=int, default=6); ap.add_argument("--salida", default="docs")
    ap.add_argument("--sin-reentrenar", action="store_true")
    ap.add_argument("--api", help="URL de la API (p. ej. http://api:8000): los lotes se predicen vía POST /predecir "
                                  "y la API registra cada predicción en Snowflake (PREDICCIONES)")
    a = ap.parse_args()
    out = Path(a.salida); out.mkdir(exist_ok=True, parents=True)

    df, meta = cargar_datos(a.csv)
    train, test = df[df["conjunto"] == "train"], df[df["conjunto"] != "train"]
    uri = config.MODELO_URI
    if uri.startswith("models:/"): mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    modelo = mlflow.sklearn.load_model(uri)
    umbral = config.UMBRAL_DEFAULT
    if uri.startswith('models:/'):
        mv = mlflow.MlflowClient().get_model_version_by_alias(config.NOMBRE_MODELO, config.ALIAS_CHAMPION)
        umbral = float(mlflow.get_run(mv.run_id).data.metrics.get('umbral_negocio', umbral))
    cols = columnas_firma(uri)                                   # las 36 columnas de la firma del modelo
    num = [c for c in config.FEATURES_NUM_DERIVA if c in df.columns]
    cat = [c for c in config.FEATURES_CAT_DERIVA if c in df.columns]
    base_pos = float((modelo.predict_proba(train[cols].sample(min(5000, len(train)), random_state=1))[:, 1] >= umbral).mean())

    lotes = partir_en_lotes(test, a.lotes)
    pred_rows, mon_rows, alert_rows, drift_rows, corridas = [], [], [], [], []
    consecutivos, historico, anterior = 0, [train], None
    for i, lote in enumerate(lotes, 1):
        lote_id = f"L{i:02d}"
        induce = (i == a.lote_deriva)
        if induce: lote = inducir_deriva(lote)
        t0 = time.perf_counter()
        if a.api:
            proba = predecir_por_api(a.api, lote, lote_id)
        else:
            proba = modelo.predict_proba(lote[cols])[:, 1]
        lat_ms = (time.perf_counter() - t0) * 1000 / len(lote)
        y = lote[config.COL_OBJETIVO].to_numpy()
        ing = ingreso_reserva(lote)
        m = metricas_lote(y, proba, umbral, ing)
        util_modelo = m["utilidad_usd"]
        util_base = utilidad_neta(y, (score_regla_negocio(lote) >= UMBRAL_REGLA).astype(int), ing)
        util_nada = utilidad_no_hacer_nada()
        d = deriva_por_feature(train, lote, num, cat); d.insert(0, "lote_id", lote_id)
        d_ant = deriva_por_feature(anterior, lote, num, cat) if anterior is not None else None
        q = calidad_datos(train, lote, num, cat)
        cd = concept_drift(m["pr_auc"], CV_MEDIA, CV_STD)
        fila = dict(lote_id=lote_id, deriva_inducida=induce, **m, utilidad_baseline_usd=util_base,
                    utilidad_sin_modelo_usd=util_nada, utilidad_vs_baseline=util_modelo - util_base,
                    pr_auc_lote=m["pr_auc"], psi_max=float(d["psi"].max()), feature_psi_max=d.loc[d["psi"].idxmax(), "feature"],
                    psi_max_vs_anterior=float(d_ant["psi"].max()) if d_ant is not None else float("nan"),
                    n_features_accion=int((d["estado_psi"] == "ACCION").sum()), **q,
                    z_vs_cv=cd["z"], deriva_concepto=cd["deriva_concepto"], latencia_ms_fila=lat_ms,
                    prob_media=float(proba.mean()), prob_p90=float(np.quantile(proba, .9)))
        fila["tasa_positivos_predichos_delta"] = abs(m["tasa_positivos_predichos"] - base_pos)
        mon_rows.append(fila); drift_rows.append(d); anterior = lote
        alert_rows += evaluar_alertas(lote_id, fila, PISO, CRITICO)
        for j in range(len(lote)):
            pred_rows.append(dict(lote_id=lote_id, fila=j, probabilidad=float(proba[j]), prediccion=int(proba[j] >= umbral),
                                  real=int(y[j]), accion="OFRECER_INCENTIVO" if proba[j] >= umbral else "SIN_ACCION"))
        # disparador de reentrenamiento: PR-AUC bajo el piso N lotes consecutivos
        consecutivos = consecutivos + 1 if m["pr_auc"] < PISO else 0
        evento = None
        if consecutivos >= N_LOTES_REENTRENAR and not a.sin_reentrenar:
            from src.reentrenar import reentrenar
            ventana = pd.concat(historico[-1:] + [lotes[k] for k in range(i - 1)], ignore_index=True)   # Train + lotes previos
            res = reentrenar(ventana, lote, razon=f"PR-AUC<{PISO:.3f} en {consecutivos} lotes seguidos ({lote_id})")
            evento = res; consecutivos = 0
            corridas.append(dict(lote_id=lote_id, **{k: res[k] for k in ("run_id", "version_challenger", "version_champion", "razon")},
                                 util_champion=res["champion"]["utilidad_usd"], util_challenger=res["challenger"]["utilidad_usd"],
                                 promover=res["decision"]["promover"]))
        print(f"{lote_id} n={m['n']} PR-AUC={m['pr_auc']:.3f} util=${util_modelo:,.0f} base=${util_base:,.0f} "
              f"PSI max={fila['psi_max']:.2f} {'[DERIVA INDUCIDA]' if induce else ''}{' [REENTRENADO]' if evento else ''}")

    pd.DataFrame(pred_rows).to_csv(out / "predicciones.csv", index=False)
    pd.DataFrame(mon_rows).to_csv(out / "monitoreo.csv", index=False)
    pd.DataFrame(alert_rows).to_csv(out / "alertas.csv", index=False)
    pd.concat(drift_rows).to_csv(out / "deriva_features.csv", index=False)
    pd.DataFrame(corridas).to_csv(out / "reentrenamientos.csv", index=False)
    print("Exportado en", out.resolve())


if __name__ == "__main__":
    main()
