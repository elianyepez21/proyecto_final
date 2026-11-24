"""Conversión de filas de la OBT al cuerpo JSON que acepta la API (sirve para pruebas y para la simulación)."""
import pandas as pd


def _opcional(v):
    return None if pd.isna(v) else float(v)


def fila_a_reserva(fila: pd.Series) -> dict:
    """Fila de la OBT -> reserva tal como la enviaría el sistema de reservas (solo lo que se sabe al reservar)."""
    fecha = pd.Timestamp(fila["fecha"]).date().isoformat()
    booking = fila.get("booking_key")
    return {"id_externo": None if booking is None or pd.isna(booking) else str(booking), "fecha_llegada": fecha,
            "hotel_nombre": fila["hotel_nombre"], "lead_time": int(fila["lead_time"]), "adultos": int(fila["adultos"]),
            "ninos": int(fila["ninos"]), "bebes": int(fila["bebes"]), "noches_fin_semana": int(fila["noches_fin_semana"]),
            "noches_semana": int(fila["noches_semana"]), "adr": _opcional(fila["adr"]),
            "segmento_mercado": fila["segmento_mercado"], "canal_distribucion": fila["canal_distribucion"],
            "pais_codigo": fila["pais_codigo"], "tipo_cliente": fila["tipo_cliente"],
            "tipo_deposito": fila["tipo_deposito"], "tipo_habitacion_reservada": fila["tipo_habitacion_reservada"],
            "plan_comida": fila["plan_comida"], "agent_id": _opcional(fila["agent_id"]),
            "es_cliente_repetido": int(fila["es_cliente_repetido"]),
            "cancelaciones_previas": int(fila["cancelaciones_previas"]),
            "reservas_previas_no_canceladas": int(fila["reservas_previas_no_canceladas"]),
            "dias_lista_espera": int(fila["dias_lista_espera"]), "tiene_empresa": bool(fila["tiene_empresa"]),
            "n_filas_identicas": int(fila["n_filas_identicas"])}


def lote_a_payloads(lote: pd.DataFrame, tamano: int = 500):
    """Trozos de hasta `tamano` reservas listos para POST /predecir."""
    filas = [fila_a_reserva(f) for _, f in lote.iterrows()]
    for i in range(0, len(filas), tamano):
        yield filas[i:i + tamano]
