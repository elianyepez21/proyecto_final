"""Métricas técnicas y de negocio compartidas por simulación, monitoreo, reentrenamiento y tests.

Utilidad (opción A del PSet 1, igual al PSet 3): por cada reserva en que se interviene,
    utilidad = y * efectividad * ingreso - costo,   ingreso = adr * noches (>= 1).
No intervenir vale 0. El valor depende de dos supuestos (efectividad, costo) que mide el piloto A/B."""
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from src import config


def total_noches(df: pd.DataFrame) -> pd.Series:
    """Mismo cálculo que GeneradorFeaturesReserva: noches de semana + fin de semana, mínimo 1."""
    return (pd.to_numeric(df["noches_fin_semana"], errors="coerce").fillna(0)
            + pd.to_numeric(df["noches_semana"], errors="coerce").fillna(0)).clip(lower=1)


def ingreso_reserva(df: pd.DataFrame) -> np.ndarray:
    """Ingreso en riesgo de la reserva: adr (faltante = 0) por noches."""
    return (pd.to_numeric(df["adr"], errors="coerce").fillna(0) * total_noches(df)).to_numpy(dtype=float)


def utilidad_neta(y_true, intervenir, ingreso, efectividad: float = None, costo: float = None) -> float:
    e = config.EFECTIVIDAD if efectividad is None else efectividad
    c = config.COSTO_INTERVENCION if costo is None else costo
    y = np.asarray(y_true).astype(float)
    i = np.asarray(intervenir).astype(float)
    ing = np.asarray(ingreso, dtype=float)
    return float(np.sum(i * (y * e * ing - c)))


def utilidad_no_hacer_nada(y_true=None, ingreso=None) -> float:
    """Sin intervenir no hay ingreso recuperado ni costo: 0 USD (referencia 'no hacer nada')."""
    return 0.0


def utilidad_intervenir_todas(y_true, ingreso, efectividad: float = None, costo: float = None) -> float:
    return utilidad_neta(y_true, np.ones(len(np.asarray(y_true))), ingreso, efectividad, costo)


def metricas_lote(y_true, proba, umbral: float, ingreso) -> dict:
    y_true = np.asarray(y_true).astype(int)
    proba = np.asarray(proba)
    pred = (proba >= umbral).astype(int)
    tp = int(((y_true == 1) & (pred == 1)).sum()); fp = int(((y_true == 0) & (pred == 1)).sum())
    fn = int(((y_true == 1) & (pred == 0)).sum())
    return {
        "n": int(len(y_true)), "tasa_cancelacion_real": float(y_true.mean()),
        "tasa_positivos_predichos": float(pred.mean()),
        "pr_auc": float(average_precision_score(y_true, proba)) if y_true.sum() else float("nan"),
        "roc_auc": float(roc_auc_score(y_true, proba)) if 0 < y_true.sum() < len(y_true) else float("nan"),
        "precision": tp / max(tp + fp, 1), "recall": tp / max(tp + fn, 1),
        "utilidad_usd": utilidad_neta(y_true, pred, ingreso),
        "utilidad_intervenir_todas_usd": utilidad_intervenir_todas(y_true, ingreso),
    }


def decidir_promocion(champ: dict, chall: dict, cv_std: float = None, margen_utilidad: float = 0.02) -> dict:
    """Regla de promoción (misma muestra etiquetada para ambos modelos):
    PROMOVER si (a) utilidad_challenger >= utilidad_champion * (1 + margen) y
                (b) PR-AUC_challenger >= PR-AUC_champion - 0.5 * std_CV (no empeora materialmente el ranking).
    La std de CV del PSet 3 (0.0272) evita promover por el ruido de un solo lote: en el PSet 3 los dos
    mejores modelos diferían por menos que esa desviación y eran indistinguibles."""
    cv_std = config.CV_STD if cv_std is None else cv_std
    base = abs(champ["utilidad_usd"]) if champ["utilidad_usd"] else 1.0
    d_util = chall["utilidad_usd"] - champ["utilidad_usd"]
    cond_a = d_util >= margen_utilidad * base
    cond_b = chall["pr_auc"] >= champ["pr_auc"] - 0.5 * cv_std
    return {"promover": bool(cond_a and cond_b), "delta_utilidad": float(d_util),
            "delta_pr_auc": float(chall["pr_auc"] - champ["pr_auc"]), "cond_utilidad": bool(cond_a),
            "cond_pr_auc": bool(cond_b)}
