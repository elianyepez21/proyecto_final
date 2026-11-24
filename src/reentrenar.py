"""Reentrenamiento: mismo src/pipeline.py y mismos hiperparámetros del champion; registra challenger,
evalúa ambos en el mismo último lote etiquetado y aplica la regla de promoción.
La aprobación humana y el movimiento del alias se hacen en Kestra (tarea pausada) con `promover()`."""
import argparse
import json

import mlflow
import pandas as pd
from mlflow import MlflowClient
from sklearn.base import clone

from src import config
from src.evaluacion import decidir_promocion, ingreso_reserva, metricas_lote
from src.modelo import columnas_firma
from src.pipeline import construir_pipeline_modelo


def hiperparametros_champion(cli: MlflowClient):
    mv = cli.get_model_version_by_alias(config.NOMBRE_MODELO, config.ALIAS_CHAMPION)
    return mv, cli.get_run(mv.run_id)


def _solo_escalares(params: dict) -> dict:
    return {k: v for k, v in params.items() if isinstance(v, (int, float, str, bool)) and v is not None}


def reentrenar(df_ventana: pd.DataFrame, lote_eval: pd.DataFrame, razon: str, cv_std: float = None) -> dict:
    """df_ventana y lote_eval llevan las 36 columnas de la firma más `is_canceled`."""
    from src.datos import obtener_commit_git
    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    cli = MlflowClient()
    mv_champ, run_champ = hiperparametros_champion(cli)
    uri_champion = f"models:/{config.NOMBRE_MODELO}@{config.ALIAS_CHAMPION}"
    champion = mlflow.sklearn.load_model(uri_champion)
    umbral = float(run_champ.data.metrics.get("umbral_negocio", config.UMBRAL_DEFAULT))
    cols = columnas_firma(uri_champion)

    X, y = df_ventana[cols], df_ventana[config.COL_OBJETIVO]
    # mismo estimador y mismos hiperparámetros que el champion (clon sin ajustar), mismo pipeline de features
    estimador = clone(champion.named_steps["modelo"])
    pipe = construir_pipeline_modelo(estimador, X)
    mlflow.set_experiment(config.EXPERIMENTO)
    with mlflow.start_run(run_name="Challenger_reentrenamiento") as run:
        mlflow.set_tags({"fase": "reentrenamiento", "razon": razon, "alias": "challenger",
                         "champion_version_base": mv_champ.version, "ventana_filas": str(len(X)),
                         "commit_git": obtener_commit_git(), "familia": type(estimador).__name__})
        mlflow.log_params(_solo_escalares(estimador.get_params()))
        pipe.fit(X, y)
        Xe, ye = lote_eval[cols], lote_eval[config.COL_OBJETIVO]
        ing = ingreso_reserva(lote_eval)
        m_ch = metricas_lote(ye, champion.predict_proba(Xe)[:, 1], umbral, ing)
        m_cn = metricas_lote(ye, pipe.predict_proba(Xe)[:, 1], umbral, ing)
        dec = decidir_promocion(m_ch, m_cn, cv_std)
        mlflow.log_metrics({f"champion_{k}": v for k, v in m_ch.items() if isinstance(v, (int, float))})
        mlflow.log_metrics({f"challenger_{k}": v for k, v in m_cn.items() if isinstance(v, (int, float))})
        mlflow.log_metric("umbral_negocio", umbral)
        mlflow.log_dict({"champion": m_ch, "challenger": m_cn, "decision": dec}, "decision_promocion.json")
        from mlflow.models import infer_signature
        mlflow.sklearn.log_model(pipe, artifact_path="model", signature=infer_signature(X.head(5), pipe.predict_proba(X.head(5))[:, 1]),
                                 input_example=X.head(5), registered_model_name=config.NOMBRE_MODELO)
    mv_new = cli.search_model_versions(f"name='{config.NOMBRE_MODELO}' and run_id='{run.info.run_id}'")[0]
    cli.set_registered_model_alias(config.NOMBRE_MODELO, config.ALIAS_CHALLENGER, mv_new.version)
    return {"run_id": run.info.run_id, "version_challenger": mv_new.version,
            "version_champion": mv_champ.version, "razon": razon, "champion": m_ch, "challenger": m_cn, "decision": dec}


def promover(version: str) -> None:
    """Mueve el alias champion a `version`. El rollback es la misma operación hacia la versión previa."""
    mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
    MlflowClient().set_registered_model_alias(config.NOMBRE_MODELO, config.ALIAS_CHAMPION, str(version))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--promover"); ap.add_argument("--rollback")
    a = ap.parse_args()
    if a.promover or a.rollback:
        promover(a.promover or a.rollback); print(json.dumps({"champion_ahora": a.promover or a.rollback}))
