"""Contratos Pydantic de la API. Los campos son las columnas de HOTELS_DB.OBT.OBT_RESERVAS que se conocen al
reservar (sin fuga). El cliente envía solo lo que sabe el sistema de reservas; la API deriva el resto con las
mismas reglas de la OBT (verificadas contra la tabla en tests/test_contrato.py):
  noches_total = fin de semana + semana · huespedes_total = adultos + niños + bebés · ingreso_estimado = adr × noches
  tiene_agente = agent_id informado · es_tarifa_cero = adr == 0 · adr_invalido = adr faltante · sin_noches = 0 noches
  calendario (anio, trimestre, mes, dia, semana_iso, dia_semana ISO) desde fecha_llegada
  es_fin_de_semana = sábado o domingo · es_temporada_alta = junio a septiembre."""
from datetime import date
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

Segmento = Literal["Aviation", "Complementary", "Corporate", "Direct", "Groups", "Offline TA/TO", "Online TA", "Undefined"]
Canal = Literal["Corporate", "Direct", "GDS", "TA/TO", "Undefined"]
TipoCliente = Literal["Contract", "Group", "Transient", "Transient-Party"]
TipoDeposito = Literal["No Deposit", "Non Refund", "Refundable"]
Habitacion = Literal["A", "B", "C", "D", "E", "F", "G", "H", "L"]
PlanComida = Literal["BB", "FB", "HB", "SC"]


class Reserva(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_externo: Optional[str] = Field(None, description="Identificador de la reserva en el sistema origen (booking_key)")
    fecha_llegada: date = Field(..., description="Fecha de llegada (AAAA-MM-DD)")
    hotel_nombre: Literal["City Hotel", "Resort Hotel"]
    lead_time: int = Field(..., ge=0, le=1000, description="Días entre la reserva y la llegada")
    adultos: int = Field(..., ge=0, le=60)
    ninos: int = Field(0, ge=0, le=20)
    bebes: int = Field(0, ge=0, le=10)
    noches_fin_semana: int = Field(..., ge=0, le=60)
    noches_semana: int = Field(..., ge=0, le=100)
    adr: Optional[float] = Field(None, ge=0, le=6000, description="Tarifa diaria promedio; None si no está disponible")
    segmento_mercado: Segmento
    canal_distribucion: Canal
    pais_codigo: str = Field(..., min_length=2, max_length=3, pattern=r"^[A-Za-z]{2,3}$")
    tipo_cliente: TipoCliente
    tipo_deposito: TipoDeposito
    tipo_habitacion_reservada: Habitacion
    plan_comida: PlanComida
    agent_id: Optional[float] = Field(None, ge=0)
    es_cliente_repetido: int = Field(0, ge=0, le=1)
    cancelaciones_previas: int = Field(0, ge=0, le=30)
    reservas_previas_no_canceladas: int = Field(0, ge=0, le=80)
    dias_lista_espera: int = Field(0, ge=0, le=500)
    tiene_empresa: bool = False
    n_filas_identicas: int = Field(1, ge=1, le=500)

    @model_validator(mode="after")
    def _huespedes(self):
        if self.adultos + self.ninos + self.bebes < 1:
            raise ValueError("la reserva debe tener al menos un huésped")
        return self

    def a_fila_modelo(self) -> dict:
        """Fila con las 36 columnas de la firma del modelo (más derivadas con las reglas de la OBT)."""
        f = self.fecha_llegada
        noches_total = self.noches_fin_semana + self.noches_semana
        iso = f.isocalendar()
        return {
            "agent_id": self.agent_id, "lead_time": self.lead_time, "noches_fin_semana": self.noches_fin_semana,
            "noches_semana": self.noches_semana, "noches_total": noches_total, "adultos": self.adultos,
            "ninos": self.ninos, "bebes": self.bebes, "huespedes_total": self.adultos + self.ninos + self.bebes,
            "adr": self.adr, "ingreso_estimado": None if self.adr is None else self.adr * noches_total,
            "es_cliente_repetido": self.es_cliente_repetido, "cancelaciones_previas": self.cancelaciones_previas,
            "reservas_previas_no_canceladas": self.reservas_previas_no_canceladas,
            "dias_lista_espera": self.dias_lista_espera, "tiene_agente": self.agent_id is not None,
            "tiene_empresa": self.tiene_empresa, "adr_invalido": self.adr is None,
            "es_tarifa_cero": self.adr is not None and self.adr == 0, "sin_noches": noches_total == 0,
            "n_filas_identicas": self.n_filas_identicas, "hotel_nombre": self.hotel_nombre,
            "anio": f.year, "trimestre": (f.month - 1) // 3 + 1, "mes": f.month, "dia": f.day,
            "semana_iso": int(iso.week), "dia_semana": f.isoweekday(),
            "es_fin_de_semana": f.isoweekday() >= 6, "es_temporada_alta": 6 <= f.month <= 9,
            "segmento_mercado": self.segmento_mercado, "canal_distribucion": self.canal_distribucion,
            "pais_codigo": self.pais_codigo.upper(), "tipo_cliente": self.tipo_cliente,
            "tipo_deposito": self.tipo_deposito, "tipo_habitacion_reservada": self.tipo_habitacion_reservada,
            "plan_comida": self.plan_comida,
        }


class SolicitudPrediccion(BaseModel):
    reservas: List[Reserva] = Field(..., min_length=1, max_length=5000)


class Prediccion(BaseModel):
    prediccion_id: str
    id_externo: Optional[str]
    probabilidad_cancelacion: float
    umbral: float
    cancela_predicho: bool
    accion: Literal["OFRECER_INCENTIVO", "SIN_ACCION"]
    motor: Literal["modelo", "fallback_regla"]


class RespuestaPrediccion(BaseModel):
    modelo_version: str
    run_id: str
    motor: str
    predicciones: List[Prediccion]
