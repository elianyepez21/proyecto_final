"""API de predicción de cancelaciones (FastAPI).
GET /salud · GET /modelo · POST /predecir · POST /admin/fallback (protegido)."""
import hmac
import time
import uuid
from collections import deque
from contextlib import asynccontextmanager

import mlflow
import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI, Header, HTTPException, Request

from api.esquemas import Prediccion, RespuestaPrediccion, SolicitudPrediccion
from src import config
from src.baseline import UMBRAL_REGLA, score_regla_negocio
from src.modelo import columnas_firma
from src.registro import registrar

ESTADO = {"modelo": None, "version": "ninguna", "run_id": "ninguno", "umbral": config.UMBRAL_DEFAULT,
          "dataset_hash": None, "fallback": config.FALLBACK_FORZADO, "error_carga": None,
          "columnas": None, "cargado_en": None}
LATENCIAS = deque(maxlen=2000)
CONTADORES = {"peticiones": 0, "errores": 0, "predicciones": 0}


def cargar_modelo(uri: str = None):
    """Carga models:/<proyecto>-modelo@champion (o un path local en pruebas).

    El cliente MLflow 2.17 no resuelve el alias en get_model_info, así que el alias se traduce primero a la versión
    concreta (models:/<nombre>/<versión>) y esa URI se usa para cargar el modelo y leer su firma."""
    uri = uri or config.MODELO_URI
    try:
        mv = None
        uri_carga = uri
        if uri.startswith("models:/"):
            mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
            cli = mlflow.MlflowClient()
            nombre, _, alias = uri.removeprefix("models:/").partition("@")
            mv = cli.get_model_version_by_alias(nombre, alias)
            uri_carga = f"models:/{nombre}/{mv.version}"
        modelo = mlflow.sklearn.load_model(uri_carga)
        columnas = columnas_firma(uri_carga)
        if mv is not None:  # trazabilidad: versión, run_id y umbral
            run = cli.get_run(mv.run_id)
            ESTADO.update(version=str(mv.version), run_id=mv.run_id,
                          dataset_hash=run.data.tags.get("dataset_hash"),
                          umbral=float(run.data.metrics.get("umbral_negocio", config.UMBRAL_DEFAULT)))
        else:  # fixture local
            info = mlflow.models.get_model_info(uri)
            ESTADO.update(version="local", run_id=info.run_id or "local",
                          umbral=float((info.metadata or {}).get("umbral_negocio", config.UMBRAL_DEFAULT)))
        ESTADO.update(modelo=modelo, columnas=columnas, error_carga=None, cargado_en=time.time())
    except Exception as e:  # noqa: BLE001
        ESTADO.update(modelo=None, error_carga=str(e))
        print(f"[api] ERROR al cargar el modelo {uri}: {type(e).__name__}: {e}", flush=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    cargar_modelo()
    yield


app = FastAPI(title="API Cancelaciones Hoteleras", version="1.1.0", lifespan=lifespan)


@app.middleware("http")
async def metricas_sistema(request: Request, call_next):
    t0 = time.perf_counter()
    CONTADORES["peticiones"] += 1
    try:
        resp = await call_next(request)
    except Exception:
        CONTADORES["errores"] += 1
        raise
    if resp.status_code >= 500:
        CONTADORES["errores"] += 1
    if request.url.path == "/predecir":   # solo predicciones: los chequeos de salud (Docker, cada 30 s) diluirían la mediana
        LATENCIAS.append((time.perf_counter() - t0) * 1000)
    return resp


def _usa_fallback() -> bool:
    return ESTADO["fallback"] or ESTADO["modelo"] is None


@app.get("/salud")
def salud():
    lat = np.array(LATENCIAS) if LATENCIAS else np.array([0.0])
    n = max(CONTADORES["peticiones"], 1)
    return {"estado": "degradado" if _usa_fallback() else "ok",
            "modelo_cargado": ESTADO["modelo"] is not None, "fallback_activo": _usa_fallback(),
            "latencia_p50_ms": round(float(np.percentile(lat, 50)), 2),
            "latencia_p95_ms": round(float(np.percentile(lat, 95)), 2),
            "tasa_error": round(CONTADORES["errores"] / n, 4),
            "peticiones": CONTADORES["peticiones"], "predicciones": CONTADORES["predicciones"]}


@app.get("/modelo")
def modelo():
    return {"nombre": config.NOMBRE_MODELO, "alias": config.ALIAS_CHAMPION, "uri": config.MODELO_URI,
            "version": ESTADO["version"], "run_id": ESTADO["run_id"], "umbral": ESTADO["umbral"],
            "dataset_hash": ESTADO["dataset_hash"], "fallback_activo": _usa_fallback(),
            "error_carga": ESTADO["error_carga"]}


def _a_dataframe(solicitud: SolicitudPrediccion) -> pd.DataFrame:
    """Construye las 36 columnas de la firma del modelo (derivando lo que el cliente no envía)."""
    df = pd.DataFrame([r.a_fila_modelo() for r in solicitud.reservas])
    for c in ("agent_id", "adr", "ingreso_estimado"):   # None -> NaN numérico (evita columnas object)
        df[c] = pd.to_numeric(df[c], errors="coerce")
    cols = ESTADO["columnas"]
    if cols:  # mismo orden y columnas que la firma; cualquier faltante -> NaN (lo manejan los imputers)
        for c in cols:
            if c not in df.columns:
                df[c] = np.nan
        df = df[list(cols)]
    return df


@app.post("/predecir", response_model=RespuestaPrediccion)
def predecir(solicitud: SolicitudPrediccion, lote_id: str = None):
    df_in = _a_dataframe(solicitud)
    motor = "fallback_regla" if _usa_fallback() else "modelo"
    if motor == "modelo":
        try:
            proba = ESTADO["modelo"].predict_proba(df_in)[:, 1]
            umbral = ESTADO["umbral"]
        except Exception as e:  # noqa: BLE001  fallo del modelo -> degradar, no caer
            ESTADO["error_carga"] = f"predict falló: {e}"
            motor = "fallback_regla"
    if motor == "fallback_regla":
        proba, umbral = score_regla_negocio(df_in), UMBRAL_REGLA
    salida, filas = [], []
    for r, p in zip(solicitud.reservas, proba):
        cancela = bool(p >= umbral)
        accion = "OFRECER_INCENTIVO" if cancela else "SIN_ACCION"
        pid = str(uuid.uuid4())
        salida.append(Prediccion(prediccion_id=pid, id_externo=r.id_externo, probabilidad_cancelacion=round(float(p), 6),
                                 umbral=umbral, cancela_predicho=cancela, accion=accion, motor=motor))
        filas.append({"prediccion_id": pid, "id_externo": r.id_externo, "lote_id": lote_id,
                      "modelo_nombre": config.NOMBRE_MODELO, "modelo_version": ESTADO["version"],
                      "run_id": ESTADO["run_id"], "dataset_hash": ESTADO["dataset_hash"], "motor": motor,
                      "probabilidad": float(p), "umbral": umbral, "accion": accion,
                      "entrada": r.model_dump(mode="json")})
    registrar(filas)
    CONTADORES["predicciones"] += len(filas)
    return RespuestaPrediccion(modelo_version=ESTADO["version"], run_id=ESTADO["run_id"], motor=motor,
                               predicciones=salida)


def _admin(x_admin_token: str = Header(default="")):
    if not config.ADMIN_TOKEN or not hmac.compare_digest(x_admin_token, config.ADMIN_TOKEN):
        raise HTTPException(status_code=403, detail="No autorizado")


@app.post("/admin/fallback")
def fijar_fallback(activo: bool, _: None = Depends(_admin)):
    """Interruptor de contingencia: fuerza el baseline de negocio sin reiniciar el contenedor."""
    ESTADO["fallback"] = activo
    return {"fallback_activo": _usa_fallback()}


@app.post("/admin/recargar")
def recargar(_: None = Depends(_admin)):
    """Recarga el alias champion (usado tras promoción o rollback)."""
    cargar_modelo()
    return {"version": ESTADO["version"], "run_id": ESTADO["run_id"], "error": ESTADO["error_carga"]}
