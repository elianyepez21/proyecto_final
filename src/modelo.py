"""Utilidades para trabajar con el modelo registrado (firma de columnas, umbral y trazabilidad)."""
import json
from typing import List, Optional

import mlflow


def columnas_firma(uri: str) -> Optional[List[str]]:
    """Columnas de entrada según la firma guardada con el modelo (36 columnas de la OBT)."""
    sig = mlflow.models.get_model_info(uri).signature
    if sig is None or sig.inputs is None:
        return None
    return [c["name"] for c in json.loads(sig.inputs.to_json())]
