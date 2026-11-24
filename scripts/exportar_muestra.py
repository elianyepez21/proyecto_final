"""Exporta una muestra REAL de la OBT (HOTELS_DB.OBT.OBT_RESERVAS) para pruebas offline/CI y deja un
resumen del esquema (docs/esquema_obt.json). Se ejecuta una sola vez, con las credenciales de Snowflake en .env:

    python scripts/exportar_muestra.py

Salidas:
  tests/fixtures/muestra.csv   -> 2.000 reservas de train (referencia) + 3.000 de test, ordenadas por fecha
  docs/esquema_obt.json        -> columnas, tipos, comprobaciones de consistencia (ingreso, calendario)
"""
import json
import sys
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from src.datos import cargar_obt_desde_snowflake  # noqa: E402

N_TRAIN, N_TEST, SEMILLA = 2000, 3000, 42


def main():
    df, meta = cargar_obt_desde_snowflake()
    print("Filas:", len(df), "| columnas:", df.shape[1], "| hash:", meta["dataset_hash"])
    print("Columnas:", list(df.columns))
    col_fecha = next(c for c in ("arrival_date", "fecha_llegada", "fecha") if c in df.columns)

    resumen = {"filas": len(df), "dataset_hash": meta["dataset_hash"], "columna_fecha": col_fecha,
               "columnas": {c: str(t) for c, t in df.dtypes.items()}}
    # Comprobaciones que la API necesita conocer
    resumen["ingreso_igual_adr_por_noches"] = float(
        ((df["ingreso_estimado"] - df["adr"] * df["noches_total"]).abs() < 1e-6).mean())
    resumen["temporada_alta_por_mes"] = {int(m): float(v) for m, v in df.groupby("mes")["es_temporada_alta"].mean().items()}
    resumen["fin_de_semana_por_dia_semana"] = {int(m): float(v) for m, v in df.groupby("dia_semana")["es_fin_de_semana"].mean().items()}
    f = pd.to_datetime(df[col_fecha])
    resumen["calendario_coincide"] = {
        "anio": float((f.dt.year == df["anio"]).mean()), "mes": float((f.dt.month == df["mes"]).mean()),
        "dia": float((f.dt.day == df["dia"]).mean()), "trimestre": float((f.dt.quarter == df["trimestre"]).mean()),
        "semana_iso": float((f.dt.isocalendar().week.astype(int) == df["semana_iso"]).mean()),
        "dia_semana_iso": float(((f.dt.dayofweek + 1) == df["dia_semana"]).mean())}
    resumen["tasa_cancelacion_por_conjunto"] = {k: float(v) for k, v in df.groupby("conjunto")["is_canceled"].mean().items()}
    resumen["valores_categoricas"] = {c: sorted(map(str, df[c].dropna().unique()))[:60]
                                      for c in df.select_dtypes("object").columns if df[c].nunique() <= 60}
    resumen["rangos_numericos"] = {c: [float(df[c].min()), float(df[c].max())]
                                   for c in df.select_dtypes("number").columns}
    resumen["rango_fechas_por_conjunto"] = {k: [str(v.min().date()), str(v.max().date())]
                                            for k, v in f.groupby(df["conjunto"])}

    train = df[df["conjunto"] == "train"].sample(N_TRAIN, random_state=SEMILLA)
    test = df[df["conjunto"] != "train"].sample(N_TEST, random_state=SEMILLA)
    muestra = pd.concat([train, test]).sort_values(col_fecha).reset_index(drop=True)
    Path(RAIZ / "tests/fixtures").mkdir(parents=True, exist_ok=True)
    muestra.to_csv(RAIZ / "tests/fixtures/muestra.csv", index=False)
    (RAIZ / "docs").mkdir(exist_ok=True)
    (RAIZ / "docs/esquema_obt.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False))
    print(f"OK: {len(muestra)} filas en tests/fixtures/muestra.csv y resumen en docs/esquema_obt.json")


if __name__ == "__main__":
    main()
