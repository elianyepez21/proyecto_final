import os
import sys
from pathlib import Path

import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures"
os.environ.setdefault("REGISTRO_SNOWFLAKE", "0")
os.environ.setdefault("LOG_LOCAL", str(Path(os.getenv("TMPDIR", "/tmp")) / "pred_test.jsonl"))
os.environ["ADMIN_TOKEN"] = "token-de-prueba"
os.environ["MODELO_URI"] = str(FIX / "modelo_fixture")
sys.path.insert(0, str(RAIZ))


@pytest.fixture(scope="session", autouse=True)
def fixture_modelo():
    if not (FIX / "modelo_fixture" / "MLmodel").exists() or not (FIX / "muestra.csv").exists():
        pytest.exit("Falta el fixture real. Ejecute scripts/exportar_muestra.py y "
                    "tests/fixtures/preparar_fixture.py (ver README).", returncode=2)


@pytest.fixture(scope="session")
def muestra() -> pd.DataFrame:
    return pd.read_csv(FIX / "muestra.csv", parse_dates=["fecha"])


@pytest.fixture()
def cliente():
    from fastapi.testclient import TestClient
    from api import main
    main.ESTADO["fallback"] = False
    main.cargar_modelo(os.environ["MODELO_URI"])
    with TestClient(main.app) as c:
        main.cargar_modelo(os.environ["MODELO_URI"])
        main.ESTADO["fallback"] = False
        yield c


RESERVA_OK = {"id_externo": "t1", "fecha_llegada": "2017-03-15", "hotel_nombre": "City Hotel", "lead_time": 120,
              "adultos": 2, "ninos": 0, "bebes": 0, "noches_fin_semana": 1, "noches_semana": 3, "adr": 95.0,
              "segmento_mercado": "Online TA", "canal_distribucion": "TA/TO", "pais_codigo": "PRT",
              "tipo_cliente": "Transient", "tipo_deposito": "No Deposit", "tipo_habitacion_reservada": "A",
              "plan_comida": "BB", "cancelaciones_previas": 0, "reservas_previas_no_canceladas": 0}


from src.payload import fila_a_reserva as reserva_desde_fila  # noqa: E402,F401
