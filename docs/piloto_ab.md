# Piloto A/B: cómo se validará el impacto económico frente al proceso actual

> Respuesta a la observación del profesor en el PSet 1 (*Viabilidad de negocio*): «Incluye en esta sección cómo validarás el
> impacto económico frente al proceso actual mediante un piloto A/B. La simulación con los datos de prueba no demuestra el
> efecto de la intervención.» La observación es correcta: en la simulación (Test 2017) las cancelaciones ya ocurrieron y nadie
> recibió el incentivo, así que la **efectividad** (20 %, escenario medio de PSet 1) y el **costo** (10 USD, supuesto propio que no viene de PSet 1) de la utilidad son supuestos, no mediciones.
> Lo único que la simulación demuestra es que el modelo **selecciona** mejor que la regla actual a quién intervenir.

## Qué se quiere saber
1. **Efecto de la intervención (e):** ¿cuánto baja la probabilidad de cancelar una reserva de riesgo cuando se ofrece el incentivo?
2. **Costo real (c):** ¿cuánto cuesta en promedio intervenir una reserva (incentivo, tiempo del personal)?
3. **Modelo vs proceso actual:** ¿la selección del modelo (τ = 0.18) deja más ingreso neto por reserva que la regla actual
   (depósito *Non Refund* o `lead_time` > 180 días)?

## Diseño en dos etapas (aleatorización al momento de la reserva)
**Etapa 1 – efecto de la intervención (responde 1 y 2).** Entre las reservas que el modelo marca (probabilidad ≥ 0.18), el
sistema asigna al azar (hash del `booking_key`, 50/50, estratificado por hotel) a **intervención** (se ofrece el incentivo) o a
**control** (sin intervención). La asignación se registrará junto a la predicción en `PREDICCIONES` (columna `GRUPO_AB`, a agregar al DDL cuando se ejecute el piloto).
- Resultado primario: tasa de cancelación en intervención vs control (efecto relativo = e). Análisis por intención de tratar.
- Resultado secundario: ingreso neto por reserva = ingreso conservado − costo real del incentivo.
- Costo real: se registra el valor del incentivo y las horas del personal por reserva intervenida.

**Etapa 2 – modelo vs proceso actual (responde 3).** Las reservas nuevas se asignan al azar a **brazo A** (regla actual) o **brazo B**
(modelo, τ = 0.18). Se compara la **utilidad neta por reserva** observada (ingreso conservado − costos) entre brazos, no la
simulada. Se corre cuando la Etapa 1 haya estimado e y c.

## Tamaño de muestra y duración (cifras de Test 2017: ≈ 130 reservas/día, ≈ 70 % marcadas → ≈ 90 marcadas/día)
Tasa de cancelación base entre las marcadas ≈ 44 % (precisión del modelo). Potencia 80 %, α = 0.05 (bilateral):

| Efecto relativo a detectar (e) | Reservas por brazo | Reservas marcadas necesarias | Duración aproximada |
|---|---|---|---|
| 30 % | ≈ 210 | ≈ 420 | ≈ 5 días |
| 20 % (escenario central) | ≈ 480 | ≈ 960 | ≈ 11 días |
| 10 % | ≈ 1.940 | ≈ 3.880 | ≈ 43 días |

**Punto de equilibrio:** intervenir una reserva marcada compensa si `precisión × e × ingreso_medio_de_canceladas > c`. Con precisión ≈ 0.45
e ingreso medio ≈ 556 USD en las canceladas marcadas, equivale a **e > ≈ 4 % si c = 10 USD** (≈ 8 % si c = 20 USD). Esto explica por qué
el modelo apenas supera a «intervenir en todas»: el incentivo es barato frente al ingreso en riesgo. Si e real fuera menor que ≈ 4 %, la
intervención en sí no vale la pena, con o sin modelo. (Cifras calculadas sobre la muestra de 3.000 reservas de Test; se recalculan con el Test completo.)

## Regla de decisión (fijada antes de empezar)
- **Escalar** si el límite inferior del IC 95 % de la utilidad neta por reserva (modelo − regla actual) es > 0.
- **Ajustar τ o la intervención** si el IC incluye 0 pero e estimado supera el punto de equilibrio.
- **Detener** si e estimado < punto de equilibrio con IC 95 % que excluye el equilibrio, o si aparece daño (quejas, cancelaciones adicionales).

## Salvaguardas éticas
El grupo control recibe el proceso actual (no se le niega servicio ni se le cobra más); la «intervención» es un beneficio
(incentivo o reconfirmación), no una sanción. Las reservas con depósito *Non Refund* conservan la regla actual en ambos brazos
mientras se investiga su anomalía (94,7 % de cancelación). La asignación y el resultado se auditan con `docs/trazabilidad.sql`.

## Qué cambia en el resto del proyecto
- Todas las cifras de utilidad se presentan como **«bajo supuestos e = 20 %, c = 10 USD»** con su sensibilidad (10/20/30 % × 5/10/20 USD).
- La conclusión de negocio («¿valió la pena?») se enuncia como condicional hasta tener los resultados de este piloto.
