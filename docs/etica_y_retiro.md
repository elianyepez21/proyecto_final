# Ética, costo de errores, retiro y fallback

## Costo de errores (métrica de negocio, opción A del PSet 1)
Por reserva intervenida: `utilidad = cancela × efectividad × ingreso − costo`, con efectividad 20 % y costo 10 USD (supuestos; ver `piloto_ab.md`).
- **Falso negativo** (no se interviene y la reserva cancela): se pierde la oportunidad de recuperar `e × ingreso` (≈ 0,2 × 556 ≈ 110 USD en una reserva promedio que cancela).
- **Falso positivo** (se interviene y la reserva no cancela): se pierde el costo del incentivo (10 USD) y se da un beneficio innecesario.
- Con τ = 0,18 el champion tiene recall ≈ 0,97 y precisión ≈ 0,44 en Test: **por diseño se prefiere sobre-ofrecer** (un FN cuesta ≈ 11× un FP). El costo recae en el hotel (margen)
  y los huéspedes marcados reciben una oferta que quizá no necesitaban; no se toman decisiones negativas sobre ellos (no se niega servicio ni se cobra más).
- Consecuencia honesta: el modelo interviene en ≈ 70 % de las reservas y supera a «intervenir en todas» solo por ≈ 9,5 % de utilidad. Su valor principal frente al proceso actual es seleccionar mejor que la regla.

## Desempeño por subgrupo (`python -m monitoreo.subgrupos` → `docs/subgrupos.csv`)
Se reportan PR-AUC, recall, tasa de ofertas y utilidad por `hotel_nombre`, `tipo_cliente`, `tipo_deposito`, `segmento_mercado`, país (top 10) y rango de lead time.
Criterio: alerta si el recall de un subgrupo con n ≥ 300 es 15 puntos menor que el global o si su tasa de ofertas es < 50 % o > 150 % de la global.
País y canal pueden ser proxies de nacionalidad; la acción (incentivo) no restringe derechos, pero se documenta y se revisa trimestralmente.

## Criterios de retiro (≥ 3)
1. Utilidad acumulada del modelo ≤ utilidad de la regla de negocio durante 3 lotes consecutivos.
2. PR-AUC < media−3σ de CV (0,531) **tras** un reentrenamiento aprobado (el reentrenamiento no arregló el problema).
3. Recall < 0,80 en un lote con n ≥ 1.000, o caída de volumen de reservas > 50 % (cambio de negocio).
4. Cambio de política (p. ej. se elimina el depósito no reembolsable) que invalida la distribución aprendida.
5. El piloto A/B estima una efectividad menor que el punto de equilibrio (≈ 4 % con c = 10 USD): la intervención no es rentable, con o sin modelo.

## Fallback demostrado
Interruptor `POST /admin/fallback` (token) → regla de negocio del PSet 3 (*Non Refund* o lead_time > 180), probado en `tests/test_comportamiento.py`.
También se activa solo si el modelo no carga o falla al predecir. Evidencia a anexar en el memo: `/salud` con `estado: degradado` y una predicción con `motor: fallback_regla`.

## Supervisión humana
Aprobación humana obligatoria para promover modelos (tarea `Pause` de Kestra). Las acciones sobre huéspedes las ejecuta personal de reservas; el modelo recomienda, no decide.
