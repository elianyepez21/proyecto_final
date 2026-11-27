"""Dashboard Streamlit: sistema, modelo, datos y resultado de negocio por lote (lee docs/*.csv)."""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import config  # noqa: E402  (solo constantes: sin dependencias pesadas)

st.set_page_config(page_title="Monitoreo cancelaciones", layout="wide")
mon = pd.read_csv("docs/monitoreo.csv"); alertas = pd.read_csv("docs/alertas.csv")
try: re = pd.read_csv("docs/reentrenamientos.csv")
except Exception: re = pd.DataFrame()
piso = config.CV_MEDIA - 2 * config.CV_STD
st.title("Modelo de cancelaciones: monitoreo por lote")
st.caption(f"Utilidad opción A (fórmula de PSet 1). Efectividad {config.EFECTIVIDAD:.0%} (escenario medio de PSet 1) y costo "
           f"{config.COSTO_INTERVENCION:.0f} USD por intervención (supuesto propio, no viene de PSet 1). Ambos son supuestos "
           "hasta que el piloto A/B (docs/piloto_ab.md) los mida.")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Utilidad modelo (total)", f"${mon.utilidad_usd.sum():,.0f}")
c2.metric("vs regla de negocio", f"${(mon.utilidad_usd - mon.utilidad_baseline_usd).sum():,.0f}")
c3.metric("vs intervenir en todas", f"${(mon.utilidad_usd - mon.utilidad_intervenir_todas_usd).sum():,.0f}")
c4.metric("Alertas críticas", int((alertas.severidad == "CRITICA").sum()) if len(alertas) else 0)
t0, t1, t2, t3, t4 = st.tabs(["Sistema", "Negocio", "Modelo", "Datos", "Alertas"])
with t0:
    cols_sis = [c for c in ("latencia_ms_fila",) if c in mon]
    st.plotly_chart(px.line(mon, x="lote_id", y=cols_sis, markers=True), use_container_width=True)
    st.caption("Latencia, p95 y tasa de error en vivo: GET /salud de la API.")
with t1:
    u = mon.melt("lote_id", ["utilidad_usd", "utilidad_baseline_usd", "utilidad_intervenir_todas_usd"], "serie", "USD")
    st.plotly_chart(px.line(u, x="lote_id", y="USD", color="serie", markers=True), use_container_width=True)
    st.caption("No intervenir = 0 USD por definición.")
with t2:
    f = px.line(mon, x="lote_id", y=["pr_auc", "roc_auc", "precision", "recall"], markers=True)
    f.add_hline(y=piso, line_dash="dot", annotation_text=f"piso (CV−2σ) = {piso:.3f}"); st.plotly_chart(f, use_container_width=True)
    st.plotly_chart(px.bar(mon, x="lote_id", y=["tasa_positivos_predichos", "tasa_cancelacion_real"], barmode="group"), use_container_width=True)
with t3:
    st.plotly_chart(px.bar(mon, x="lote_id", y=["psi_max", "psi_max_vs_anterior"], barmode="group", hover_data=["feature_psi_max"]), use_container_width=True)
    st.dataframe(mon[["lote_id", "deriva_inducida", "pct_faltantes", "pct_fuera_rango", "pct_categorias_no_vistas", "n_features_accion"]])
with t4:
    st.dataframe(alertas)
    if len(re): st.subheader("Reentrenamientos"); st.dataframe(re)
