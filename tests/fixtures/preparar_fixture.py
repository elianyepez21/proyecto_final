"""Prepara el fixture de pruebas con el modelo REAL (no sintético):
  1) copia el artefacto del champion a tests/fixtures/modelo_fixture
  2) calcula la PR-AUC del modelo sobre la parte Test de tests/fixtures/muestra.csv (muestra real de la OBT)
     y la guarda en metrica_esperada.json para el test de reproducibilidad.
Uso (con MLflow arriba):   python tests/fixtures/preparar_fixture.py
Uso con una carpeta local: python tests/fixtures/preparar_fixture.py --origen ruta/al/artefacto/model
Se ejecuta de nuevo solo cuando cambia el champion; el resultado se versiona en git."""
import argparse
import json
import shutil
import sys
from pathlib import Path

import mlflow
import pandas as pd
from sklearn.metrics import average_precision_score

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from src import config  # noqa: E402
from src.modelo import columnas_firma  # noqa: E402

DESTINO = Path(__file__).parent / "modelo_fixture"
MUESTRA = Path(__file__).parent / "muestra.csv"
META = Path(__file__).parent / "metrica_esperada.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--origen", help="carpeta local del artefacto 'model' (si se omite, se usa el alias champion)")
    a = ap.parse_args()
    if a.origen:
        origen, run_id, version = Path(a.origen), None, "local"
    else:
        mlflow.set_tracking_uri(config.MLFLOW_TRACKING_URI)
        mv = mlflow.MlflowClient().get_model_version_by_alias(config.NOMBRE_MODELO, config.ALIAS_CHAMPION)
        origen = Path(mlflow.artifacts.download_artifacts(f"models:/{config.NOMBRE_MODELO}@{config.ALIAS_CHAMPION}"))
        run_id, version = mv.run_id, str(mv.version)
    if DESTINO.exists():
        shutil.rmtree(DESTINO)
    shutil.copytree(origen, DESTINO)
    sys.path.insert(0, str(RAIZ))
    modelo = mlflow.sklearn.load_model(str(DESTINO))
    cols = columnas_firma(str(DESTINO))
    df = pd.read_csv(MUESTRA)
    test = df[df["conjunto"] != "train"]
    pr = float(average_precision_score(test[config.COL_OBJETIVO], modelo.predict_proba(test[cols])[:, 1]))
    META.write_text(json.dumps({"pr_auc_esperada": pr, "filas_test": int(len(test)), "tolerancia": 1e-6,
                                "champion_version": version, "run_id": run_id}, indent=2))
    print(f"fixture listo ({version}); PR-AUC en la muestra de Test = {pr:.6f}")


if __name__ == "__main__":
    main()
