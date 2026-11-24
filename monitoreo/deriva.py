"""Métricas de deriva: PSI, KS (numéricas), chi-cuadrado (categóricas), calidad de datos y concept drift.

Umbrales de PSI (justificación en docs/): se usan los de la práctica de scoring crediticio
(<0.10 estable, 0.10–0.25 vigilancia, >0.25 acción) pero se ajustan por tamaño de lote:
con lotes pequeños (n < 1,000) el PSI tiene ruido de muestreo ~ (bins-1)/n, por eso se reporta
también el piso de ruido esperado y se exige que PSI lo supere antes de alertar."""
from typing import Dict, Iterable, Optional

import numpy as np
import pandas as pd
from scipy import stats

PSI_VIGILANCIA, PSI_ACCION = 0.10, 0.25
P_VALOR = 0.01  # nivel para KS / chi-cuadrado (bajo, porque con n grande todo sale "significativo")


def _bins_cuantiles(ref: pd.Series, n_bins: int = 10) -> np.ndarray:
    q = np.unique(np.nanquantile(ref.dropna(), np.linspace(0, 1, n_bins + 1)))
    if len(q) < 3:
        q = np.array([-np.inf, np.nanmedian(ref), np.inf])
    q[0], q[-1] = -np.inf, np.inf
    return q


def psi_numerica(ref: pd.Series, act: pd.Series, n_bins: int = 10, eps: float = 1e-4) -> float:
    bins = _bins_cuantiles(ref, n_bins)
    p = np.histogram(ref.dropna(), bins)[0] / max(ref.notna().sum(), 1)
    q = np.histogram(act.dropna(), bins)[0] / max(act.notna().sum(), 1)
    p, q = np.clip(p, eps, None), np.clip(q, eps, None)
    return float(np.sum((q - p) * np.log(q / p)))


def psi_categorica(ref: pd.Series, act: pd.Series, eps: float = 1e-4, top: int = 10) -> float:
    """PSI sobre las `top` categorías más frecuentes de la referencia + 'OTRAS'. Agrupar las raras evita que
    variables de alta cardinalidad (pais_codigo, ~150 valores) inflen el PSI por puro ruido de muestreo; las
    categorías nuevas caen en 'OTRAS' y además se miden aparte en `calidad_datos` (categorías no vistas)."""
    principales = ref.value_counts().head(top).index
    agrupar = lambda s: s.dropna().where(s.dropna().isin(principales), "OTRAS")  # noqa: E731
    r, a = agrupar(ref), agrupar(act)
    cats = sorted(set(r.unique()) | set(a.unique()), key=str)
    p = r.value_counts(normalize=True).reindex(cats).fillna(0).clip(lower=eps)
    q = a.value_counts(normalize=True).reindex(cats).fillna(0).clip(lower=eps)
    return float(np.sum((q - p) * np.log(q / p)))


def ks_numerica(ref: pd.Series, act: pd.Series):
    r = stats.ks_2samp(ref.dropna(), act.dropna())
    return float(r.statistic), float(r.pvalue)


def chi2_categorica(ref: pd.Series, act: pd.Series, top: int = 30):
    """Chi-cuadrado de homogeneidad sobre las `top` categorías de referencia + 'OTRAS'."""
    principales = ref.value_counts().head(top).index
    f = lambda s: s.where(s.isin(principales), "OTRAS").value_counts()  # noqa: E731
    tabla = pd.concat([f(ref), f(act)], axis=1).fillna(0)
    tabla = tabla.loc[(tabla.sum(axis=1) > 0)]
    if tabla.shape[0] < 2:
        return 0.0, 1.0
    chi2, p, _, _ = stats.chi2_contingency(tabla.values)
    return float(chi2), float(p)


def clasificar_psi(psi: float, n: int) -> str:
    ruido = 9 / max(n, 1)          # ~ (bins-1)/n
    if psi < max(PSI_VIGILANCIA, 2 * ruido):
        return "ESTABLE"
    return "ACCION" if psi >= PSI_ACCION else "VIGILANCIA"


def deriva_por_feature(ref: pd.DataFrame, act: pd.DataFrame, numericas: Iterable[str],
                       categoricas: Iterable[str]) -> pd.DataFrame:
    filas = []
    for c in numericas:
        if c not in act.columns:
            continue
        psi = psi_numerica(ref[c], act[c]); ks, pk = ks_numerica(ref[c], act[c])
        filas.append(dict(feature=c, tipo="numerica", psi=psi, estadistico=ks, p_valor=pk,
                          prueba="KS", estado_psi=clasificar_psi(psi, len(act)), n=len(act)))
    for c in categoricas:
        if c not in act.columns:
            continue
        psi = psi_categorica(ref[c], act[c]); chi, pc = chi2_categorica(ref[c], act[c])
        filas.append(dict(feature=c, tipo="categorica", psi=psi, estadistico=chi, p_valor=pc,
                          prueba="chi2", estado_psi=clasificar_psi(psi, len(act)), n=len(act)))
    return pd.DataFrame(filas)


def calidad_datos(ref: pd.DataFrame, act: pd.DataFrame, numericas, categoricas) -> Dict[str, float]:
    """% faltantes, fuera de rango (vs [p0.1, p99.9] de referencia) y categorías no vistas."""
    faltantes = float(act[list(numericas) + list(categoricas)].isna().mean().mean())
    fuera = []
    for c in numericas:
        lo, hi = ref[c].quantile([0.001, 0.999])
        fuera.append(((act[c] < lo) | (act[c] > hi)).mean())
    no_vistas = []
    for c in categoricas:
        vistas = set(ref[c].dropna().unique())
        no_vistas.append((~act[c].dropna().isin(vistas)).mean() if act[c].notna().any() else 0.0)
    return {"pct_faltantes": faltantes, "pct_fuera_rango": float(np.mean(fuera)) if fuera else 0.0,
            "pct_categorias_no_vistas": float(np.mean(no_vistas)) if no_vistas else 0.0}


def concept_drift(metrica_lote: float, cv_media: float, cv_std: float, k: float = 2.0) -> Dict[str, object]:
    """Compara la métrica del lote contra la media/desv. de CV del PSet 3.
    Alerta si cae por debajo de media - k*std (k=2 ~ 97.5% unilateral bajo normalidad)."""
    z = (metrica_lote - cv_media) / cv_std if cv_std > 0 else 0.0
    return {"z": float(z), "piso": cv_media - k * cv_std, "deriva_concepto": bool(metrica_lote < cv_media - k * cv_std)}
