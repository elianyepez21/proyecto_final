import numpy as np
import pandas as pd

from monitoreo.alertas import evaluar_alertas
from monitoreo.deriva import chi2_categorica, clasificar_psi, concept_drift, ks_numerica, psi_categorica, psi_numerica


def test_psi_cero_sin_cambio_y_alto_con_cambio():
    r = np.random.default_rng(0)
    a, b, c = (pd.Series(r.normal(0, 1, 5000)) for _ in range(3))
    assert psi_numerica(a, b) < 0.05
    assert psi_numerica(a, c + 1.5) > 0.25
    assert ks_numerica(a, c + 1.5)[1] < 0.01


def test_categorica_detecta_categoria_nueva():
    ref = pd.Series(["PRT"] * 600 + ["GBR"] * 400); act = pd.Series(["PRT"] * 300 + ["GBR"] * 400 + ["ZZZ"] * 300)
    assert psi_categorica(ref, act) > 0.25 and chi2_categorica(ref, act)[1] < 0.01
    assert clasificar_psi(0.30, 1000) == "ACCION" and clasificar_psi(0.02, 1000) == "ESTABLE"


def test_concept_drift_y_alertas():
    from src import config
    assert concept_drift(0.40, config.CV_MEDIA, config.CV_STD)["deriva_concepto"]
    assert not concept_drift(0.60, config.CV_MEDIA, config.CV_STD)["deriva_concepto"]
    piso, critico = config.CV_MEDIA - 2 * config.CV_STD, config.CV_MEDIA - 3 * config.CV_STD
    a = evaluar_alertas("L6", {"psi_max": 1.5, "pr_auc_lote": 0.45, "pct_faltantes": 0.01}, piso, critico)
    assert {x["metrica"] for x in a} == {"psi_max", "pr_auc_lote"} and all(x["severidad"] == "CRITICA" for x in a)
    assert [x["severidad"] for x in evaluar_alertas("L2", {"psi_max": 0.4}, piso, critico)] == ["ADVERTENCIA"]
    assert evaluar_alertas("L3", {"psi_max": 0.4, "pr_auc_lote": 0.62}, piso, critico)[0]["metrica"] == "psi_max"
