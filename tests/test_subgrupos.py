import os

import mlflow

from monitoreo.subgrupos import desempeno_por_subgrupo
from src.modelo import columnas_firma


def test_subgrupos_sobre_muestra_real(muestra):
    test = muestra[muestra["conjunto"] != "train"].reset_index(drop=True)
    modelo = mlflow.sklearn.load_model(os.environ["MODELO_URI"])
    res = desempeno_por_subgrupo(test, modelo.predict_proba(test[columnas_firma(os.environ["MODELO_URI"])])[:, 1], 0.18)
    assert {"hotel_nombre", "tipo_cliente", "pais_top10", "rango_lead_time"} <= set(res["dimension"])
    assert res["recall"].between(0, 1).all() and (res["n"] >= 30).all()
