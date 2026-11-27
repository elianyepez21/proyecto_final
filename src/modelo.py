"""Utilidades para trabajar con el modelo registrado (firma de columnas, umbral y trazabilidad)."""
import json
from typing import List, Optional

import mlflow


def resolver_uri(uri: str) -> str:
    """Traduce models:/<nombre>@<alias> a models:/<nombre>/<versión>.

    El cliente MLflow 2.17 no resuelve alias en get_model_info (lo toma como parte del nombre del modelo),
    así que se resuelve aquí. Cualquier otra URI (versión, ruta local) se devuelve igual."""
    if uri.startswith("models:/") and "@" in uri:
        nombre, _, alias = uri.removeprefix("models:/").partition("@")
        mv = mlflow.MlflowClient().get_model_version_by_alias(nombre, alias)
        return f"models:/{nombre}/{mv.version}"
    return uri


def columnas_firma(uri: str) -> Optional[List[str]]:
    """Columnas de entrada según la firma guardada con el modelo (36 columnas de la OBT)."""
    sig = mlflow.models.get_model_info(resolver_uri(uri)).signature
    if sig is None or sig.inputs is None:
        return None
    return [c["name"] for c in json.loads(sig.inputs.to_json())]
