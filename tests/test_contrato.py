import os

import numpy as np
import pandas as pd

from api import main
from api.esquemas import Reserva
from src.modelo import columnas_firma
from tests.conftest import RESERVA_OK, reserva_desde_fila


def test_salud(cliente):
    r = cliente.get("/salud"); assert r.status_code == 200
    assert {"estado", "modelo_cargado", "latencia_p95_ms", "tasa_error"} <= r.json().keys()


def test_modelo_trazabilidad(cliente):
    j = cliente.get("/modelo").json()
    assert {"version", "run_id", "umbral", "uri"} <= j.keys() and j["umbral"] == 0.18


def test_predecir_forma_respuesta(cliente):
    r = cliente.post("/predecir", json={"reservas": [RESERVA_OK]}); assert r.status_code == 200
    p = r.json()["predicciones"][0]
    assert p["prediccion_id"] and 0 <= p["probabilidad_cancelacion"] <= 1
    assert p["accion"] in {"OFRECER_INCENTIVO", "SIN_ACCION"} and p["motor"] == "modelo"
    assert p["cancela_predicho"] == (p["probabilidad_cancelacion"] >= p["umbral"])


def test_validacion_422(cliente):
    malos = ({"lead_time": -5}, {"hotel_nombre": "Hostal"}, {"adr": -1}, {"adultos": "muchos"},
             {"tipo_deposito": "Gratis"}, {"fecha_llegada": "15/03/2017"}, {"pais_codigo": "P"},
             {"adultos": 0, "ninos": 0, "bebes": 0}, {"campo_inventado": 1})
    for cambio in malos:
        r = cliente.post("/predecir", json={"reservas": [{**RESERVA_OK, **cambio}]})
        assert r.status_code == 422, cambio
    assert cliente.post("/predecir", json={"reservas": []}).status_code == 422
    for faltante in ("lead_time", "tipo_deposito", "fecha_llegada"):
        campo = {k: v for k, v in RESERVA_OK.items() if k != faltante}
        assert cliente.post("/predecir", json={"reservas": [campo]}).status_code == 422, faltante


def test_adr_faltante_es_valido(cliente):
    r = cliente.post("/predecir", json={"reservas": [{**RESERVA_OK, "adr": None}]})
    assert r.status_code == 200 and r.json()["predicciones"][0]["motor"] == "modelo"


def test_columnas_derivadas_coinciden_con_la_obt(muestra):
    """Las 36 columnas que la API deriva deben ser idénticas a las de la OBT (regla de negocio y calendario)."""
    cols = columnas_firma(os.environ["MODELO_URI"])
    sub = muestra.sample(400, random_state=0)
    for _, fila in sub.iterrows():
        derivada = Reserva(**reserva_desde_fila(fila)).a_fila_modelo()
        assert set(derivada) == set(cols)
        for c in cols:
            a, b = derivada[c], fila[c]
            if isinstance(a, float) or pd.isna(b) or a is None:
                assert (a is None or pd.isna(a)) == pd.isna(b), (c, a, b)
                if not pd.isna(b):
                    assert np.isclose(a, b), (c, a, b)
            else:
                assert a == b or str(a) == str(b), (c, a, b)


def test_api_reproduce_el_modelo_sobre_filas_reales(cliente, muestra):
    """Mismas probabilidades por la API que llamando al modelo con la fila original de la OBT."""
    sub = muestra[muestra["conjunto"] == "test"].sample(60, random_state=1)
    cuerpo = {"reservas": [reserva_desde_fila(f) for _, f in sub.iterrows()]}
    r = cliente.post("/predecir", json=cuerpo); assert r.status_code == 200
    via_api = np.array([p["probabilidad_cancelacion"] for p in r.json()["predicciones"]])
    directo = main.ESTADO["modelo"].predict_proba(sub[columnas_firma(os.environ["MODELO_URI"])])[:, 1]
    assert np.allclose(via_api, directo, atol=1e-5)
