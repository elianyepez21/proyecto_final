"""Simulación de producción: parte el conjunto posterior al corte (Test: 2017-01 a 2017-08) en lotes
cronológicos —8 lotes ≈ un mes cada uno— e induce deriva (documentada) en uno de ellos."""
import numpy as np
import pandas as pd

from src import config


def partir_en_lotes(df_test: pd.DataFrame, n_lotes: int = 8, col_fecha: str = None) -> list:
    d = df_test.copy()
    col = col_fecha or (config.COL_FECHA if config.COL_FECHA in d.columns else None)
    if col:
        d = d.sort_values(col, kind="stable")
    # corte por posiciones (equivale a np.array_split pero devuelve siempre DataFrames, también con numpy 2.5/pandas 3)
    n = len(d)
    base, resto = divmod(n, n_lotes)
    lotes, ini = [], 0
    for i in range(n_lotes):
        fin = ini + base + (1 if i < resto else 0)
        lotes.append(d.iloc[ini:fin].reset_index(drop=True))
        ini = fin
    return lotes


def inducir_deriva(lote: pd.DataFrame, semilla: int = 7) -> pd.DataFrame:
    """Deriva INDUCIDA e intencional (no es un fenómeno real), documentada para el memo:
    - datos: lead_time x1.8 y adr +35 % (reservas más anticipadas y caras), 12 % de adr faltante,
      país desconocido ('ZZZ') en 8 % de las filas y segmento 'Online TA' en +20 puntos de las reservas.
    - concepto: 30 % de las cancelaciones con lead_time alto pasan a no cancelar (cambia P(y|x))."""
    rng = np.random.default_rng(semilla)
    d = lote.copy()
    d["lead_time"] = (d["lead_time"] * 1.8).round().clip(upper=990).astype(int)   # tope: la API valida lead_time <= 1000
    d["adr"] = d["adr"] * 1.35
    d.loc[rng.random(len(d)) < 0.12, "adr"] = np.nan
    d.loc[rng.random(len(d)) < 0.08, "pais_codigo"] = "ZZZ"
    d.loc[rng.random(len(d)) < 0.20, "segmento_mercado"] = "Online TA"
    if config.COL_OBJETIVO in d:
        alto = d["lead_time"] > d["lead_time"].median()
        flip = alto & (d[config.COL_OBJETIVO] == 1) & (rng.random(len(d)) < 0.30)
        d.loc[flip, config.COL_OBJETIVO] = 0
    d["ingreso_estimado"] = d["adr"] * d["noches_total"]
    return d
