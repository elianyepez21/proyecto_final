import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


class GeneradorFeaturesReserva(BaseEstimator, TransformerMixin):
    """
    Genera features derivadas disponibles estrictamente en el momento de realizar la reserva
    (sin fuga de información posterior al check-in o cancelación).
    """

    def fit(self, X: pd.DataFrame, y=None):
        return self

    def transform(self, X: pd.DataFrame) -> pd.DataFrame:
        df = X.copy()

        # 1. Total de noches y total de huéspedes
        noches_fin_semana = df.get("stays_in_weekend_nights", df.get("noches_fin_semana", 0))
        noches_semana = df.get("stays_in_week_nights", df.get("noches_semana", 0))
        df["total_noches"] = (noches_fin_semana.fillna(0) + noches_semana.fillna(0)).clip(lower=1)

        adultos = df.get("adults", df.get("adultos", 1)).fillna(1)
        ninos = df.get("children", df.get("ninos", 0)).fillna(0)
        bebes = df.get("babies", df.get("bebes", 0)).fillna(0)
        df["total_huespedes"] = (adultos + ninos + bebes).clip(lower=1)

        # 2. Feature derivada 1 (hallazgo EDA: lead_time tiene fuerte asimetría positiva / cola larga)
        # Transformación logarítmica para estabilizar varianza en modelos lineales y redes neuronales
        if "lead_time" in df.columns:
            df["log_lead_time"] = np.log1p(df["lead_time"].clip(lower=0).fillna(0))

        # 3. Feature derivada 2: tarifa diaria por huésped (adr_por_huesped)
        # Captura sensibilidad al precio según tamaño del grupo al momento de reservar
        if "adr" in df.columns:
            df["adr_por_huesped"] = df["adr"].fillna(0) / df["total_huespedes"]

        # 4. Feature derivada 3: historial previo de cancelación (ratio_cancelacion_previa)
        prev_cancel = df.get("previous_cancellations", df.get("cancelaciones_previas", 0)).fillna(0)
        prev_not_cancel = df.get("previous_bookings_not_canceled", df.get("reservas_previas_no_canceladas", 0)).fillna(0)
        total_previas = prev_cancel + prev_not_cancel
        df["ratio_cancelacion_previa"] = np.where(total_previas > 0, prev_cancel / total_previas, 0.0)

        # 5. Feature derivada 4: discrepancia entre habitación reservada y asignada en la reserva
        if "reserved_room_type" in df.columns and "assigned_room_type" in df.columns:
            df["cambio_habitacion_inicial"] = (
                df["reserved_room_type"].astype(str) != df["assigned_room_type"].astype(str)
            ).astype(int)
        elif "tipo_habitacion_reservada" in df.columns and "tipo_habitacion_asignada" in df.columns:
            df["cambio_habitacion_inicial"] = (
                df["tipo_habitacion_reservada"].astype(str) != df["tipo_habitacion_asignada"].astype(str)
            ).astype(int)

        # 6. Feature derivada 5: proporción de noches de fin de semana (viaje de ocio vs. corporativo)
        df["ratio_noches_fin_semana"] = noches_fin_semana.fillna(0) / df["total_noches"]

        return df


def construir_preprocesador(X_ejemplo: pd.DataFrame) -> ColumnTransformer:
    """
    Construye el ColumnTransformer ajustado únicamente con las columnas resultantes
    después de aplicar GeneradorFeaturesReserva.
    """
    X_trans = GeneradorFeaturesReserva().fit_transform(X_ejemplo)

    cols_numericas = X_trans.select_dtypes(include=["number", "bool"]).columns.tolist()
    cols_categoricas = X_trans.select_dtypes(include=["object", "category", "string"]).columns.tolist()

    # Convertir booleanos a int dentro de numéricas
    pipe_numerico = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    pipe_categorico = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="constant", fill_value="DESCONOCIDO")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", pipe_numerico, cols_numericas),
            ("cat", pipe_categorico, cols_categoricas),
        ],
        remainder="drop",
    )


def construir_pipeline_modelo(modelo, X_ejemplo: pd.DataFrame) -> Pipeline:
    """
    Encapsula generación de features, imputación/escalado/codificación y el estimador final
    en un único Pipeline de scikit-learn sin fuga de datos.
    """
    preprocesador = construir_preprocesador(X_ejemplo)
    return Pipeline(
        steps=[
            ("features", GeneradorFeaturesReserva()),
            ("preprocesamiento", preprocesador),
            ("modelo", modelo),
        ]
    )