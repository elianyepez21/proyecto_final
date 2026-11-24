from tests.conftest import RESERVA_OK


def _p(cliente, **cambio):
    r = cliente.post("/predecir", json={"reservas": [{**RESERVA_OK, **cambio}]}); assert r.status_code == 200
    return r.json()["predicciones"][0]


def test_deposito_no_reembolsable_y_anticipacion_aumentan_el_riesgo(cliente):
    bajo = _p(cliente, lead_time=5, tipo_deposito="No Deposit")["probabilidad_cancelacion"]
    alto = _p(cliente, lead_time=300, tipo_deposito="Non Refund")["probabilidad_cancelacion"]
    assert alto > bajo + 0.3


def test_historial_de_cancelaciones_aumenta_el_riesgo(cliente):
    sin = _p(cliente, cancelaciones_previas=0)["probabilidad_cancelacion"]
    con = _p(cliente, cancelaciones_previas=3, reservas_previas_no_canceladas=0)["probabilidad_cancelacion"]
    assert con > sin


def test_umbral_define_accion(cliente):
    for lt in (1, 60, 400):
        p = _p(cliente, lead_time=lt)
        assert (p["accion"] == "OFRECER_INCENTIVO") == (p["probabilidad_cancelacion"] >= p["umbral"])


def test_lote_conserva_orden_e_ids(cliente):
    reservas = [{**RESERVA_OK, "id_externo": f"r{i}", "lead_time": 10 * i} for i in range(5)]
    j = cliente.post("/predecir", json={"reservas": reservas}).json()
    assert [p["id_externo"] for p in j["predicciones"]] == [f"r{i}" for i in range(5)]


def test_fallback_por_interruptor_protegido(cliente):
    assert cliente.post("/admin/fallback?activo=true").status_code == 403           # sin token
    h = {"x-admin-token": "token-de-prueba"}
    assert cliente.post("/admin/fallback?activo=true", headers=h).status_code == 200
    p = _p(cliente, lead_time=200)
    assert p["motor"] == "fallback_regla" and p["accion"] == "OFRECER_INCENTIVO"    # regla: lead_time > 180
    assert _p(cliente, lead_time=10)["accion"] == "SIN_ACCION"
    assert _p(cliente, lead_time=10, tipo_deposito="Non Refund")["accion"] == "OFRECER_INCENTIVO"   # regla: Non Refund
    cliente.post("/admin/fallback?activo=false", headers=h)
    assert _p(cliente)["motor"] == "modelo"


def test_fallback_automatico_si_no_hay_modelo(cliente):
    from api import main
    main.ESTADO["modelo"] = None
    p = _p(cliente)
    assert p["motor"] == "fallback_regla"
    assert cliente.get("/salud").json()["estado"] == "degradado"
