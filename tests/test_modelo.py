import json
import os
from pathlib import Path

import mlflow
import numpy as np
import pytest
from sklearn.metrics import average_precision_score

from src import config
from src.evaluacion import (decidir_promocion, ingreso_reserva, utilidad_intervenir_todas, utilidad_neta,
                            utilidad_no_hacer_nada)
from src.modelo import columnas_firma

FIX = Path(__file__).parent / "fixtures"


def test_modelo_reproduce_metrica_registrada(muestra):
    """El champion cargado reproduce la métrica guardada al preparar el fixture, sobre una muestra real fija."""
    meta = json.loads((FIX / "metrica_esperada.json").read_text())
    test = muestra[muestra["conjunto"] != "train"]
    m = mlflow.sklearn.load_model(os.environ["MODELO_URI"])
    pr = average_precision_score(test["is_canceled"], m.predict_proba(test[columnas_firma(os.environ["MODELO_URI"])])[:, 1])
    assert abs(pr - meta["pr_auc_esperada"]) < meta["tolerancia"]
    assert pr > 0.60          # muy por encima del baseline de PSet 3 (0.29)


def test_ingreso_coincide_con_la_obt(muestra):
    ok = muestra.dropna(subset=["adr"])
    assert np.allclose(ingreso_reserva(ok), (ok["adr"] * ok["noches_total"].clip(lower=1)).to_numpy())


def test_utilidad_opcion_a():
    # 3 reservas de 100 USD de ingreso: cancelan la 1ª y la 2ª; se interviene en la 1ª y la 3ª
    y, interv, ing = [1, 1, 0], [1, 0, 1], [100.0, 100.0, 100.0]
    esperado = (1 * 0.20 * 100 - 10) + (0 - 10)          # TP: +10 ; FP: -10
    assert utilidad_neta(y, interv, ing, 0.20, 10.0) == pytest.approx(esperado)
    assert utilidad_no_hacer_nada(y, ing) == 0.0
    assert utilidad_intervenir_todas(y, ing, 0.20, 10.0) == pytest.approx(2 * 10 - 10)
    # sensibilidad: con efectividad 10 % y costo 20 USD intervenir en esta reserva ya no compensa
    assert utilidad_neta([1], [1], [100.0], 0.10, 20.0) == pytest.approx(-10.0)


def test_parametros_de_negocio_son_los_del_pset3():
    assert (config.EFECTIVIDAD, config.COSTO_INTERVENCION, config.UMBRAL_DEFAULT) == (0.20, 10.0, 0.18)
    assert (config.CV_MEDIA, config.CV_STD) == (0.6122, 0.0272)


def test_regla_de_promocion():
    champ = {"utilidad_usd": 1000.0, "pr_auc": 0.65}
    assert decidir_promocion(champ, {"utilidad_usd": 1100.0, "pr_auc": 0.65})["promover"]
    assert not decidir_promocion(champ, {"utilidad_usd": 1010.0, "pr_auc": 0.65})["promover"]   # mejora < 2 %
    assert not decidir_promocion(champ, {"utilidad_usd": 1500.0, "pr_auc": 0.60})["promover"]   # ranking peor (> 0.5*std)
    # los dos mejores del PSet 3 diferían 0.0025 de PR-AUC (< std 0.0272): no justifica por sí solo promover
    assert decidir_promocion(champ, {"utilidad_usd": 1100.0, "pr_auc": 0.6475})["promover"]
