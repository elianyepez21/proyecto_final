"""Baseline de negocio = la regla del PSet 3 (notebook 05): intervenir si el depósito es 'Non Refund' o
lead_time > 180 días. Es transparente, no requiere MLflow y sirve de fallback cuando el modelo no está
disponible o se activa el interruptor de contingencia."""
import numpy as np
import pandas as pd

UMBRAL_REGLA = 0.5   # la regla devuelve 0/1
LEAD_TIME_REGLA = 180


def score_regla_negocio(df: pd.DataFrame) -> np.ndarray:
    lead = pd.to_numeric(df.get("lead_time", pd.Series(0, index=df.index)), errors="coerce").fillna(0)
    dep = df.get("tipo_deposito", pd.Series("", index=df.index)).astype(str) == "Non Refund"
    return ((lead > LEAD_TIME_REGLA) | dep).astype(float).to_numpy()
