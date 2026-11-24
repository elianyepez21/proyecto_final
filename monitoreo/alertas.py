"""Reglas de alerta: umbral, severidad, acción esperada y responsable (ver docs/alertas)."""
from typing import Dict, List

import pandas as pd

# metrica -> (umbral_warning, umbral_critico, sentido, accion, responsable)
REGLAS = {
    # PSI vs Train: el crítico se eleva a 1.0 porque adr y país tienen deriva natural (estacionalidad y alza de
    # precios 2015-17) que ya supera 0.25 en meses sanos; ver docs/monitoreo.md.
    "psi_max": (0.25, 1.00, "mayor", "Revisar feature; si crítico, evaluar reentrenamiento", "Ciencia de datos"),
    # PSI vs el lote anterior: cambio brusco mes a mes (umbrales estándar 0.25 / 0.50 de scoring)
    "psi_max_vs_anterior": (0.25, 0.50, "mayor", "Cambio brusco de datos: revisar ingesta y fuente", "Ingeniería de datos"),
    "pr_auc_lote": (None, None, "menor", "Comparar vs piso CV; N lotes seguidos => reentrenar", "Ciencia de datos"),
    "utilidad_vs_baseline": (0.0, -1.0, "menor", "Si el modelo rinde menos que la regla => activar fallback", "Producto/Negocio"),
    "pct_faltantes": (0.05, 0.15, "mayor", "Revisar pipeline de ingesta/OBT", "Ingeniería de datos"),
    "pct_categorias_no_vistas": (0.02, 0.10, "mayor", "Revisar catálogos nuevos (país, agente, canal)", "Ingeniería de datos"),
    "latencia_p95_ms": (300, 1000, "mayor", "Revisar recursos del contenedor", "Ingeniería/MLOps"),
    "tasa_error": (0.01, 0.05, "mayor", "Revisar logs; activar fallback si persiste", "Ingeniería/MLOps"),
    "tasa_positivos_predichos_delta": (0.10, 0.20, "mayor", "Posible deriva de predicción o de datos", "Ciencia de datos"),
}


def evaluar_alertas(lote_id: str, metricas: Dict[str, float], piso_pr_auc: float, critico_pr_auc: float) -> List[dict]:
    reglas = dict(REGLAS)
    reglas["pr_auc_lote"] = (piso_pr_auc, critico_pr_auc, "menor", *REGLAS["pr_auc_lote"][3:])
    alertas = []
    for m, (w, c, sentido, accion, resp) in reglas.items():
        if m not in metricas or metricas[m] is None or pd.isna(metricas[m]):
            continue
        v = metricas[m]
        crit = (v >= c) if sentido == "mayor" else (v <= c)
        warn = (v >= w) if sentido == "mayor" else (v <= w)
        if crit or warn:
            alertas.append(dict(lote_id=lote_id, metrica=m, valor=round(float(v), 4),
                                umbral=c if crit else w, severidad="CRITICA" if crit else "ADVERTENCIA",
                                accion=accion, responsable=resp))
    return alertas
