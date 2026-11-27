# Ética, costo de errores, retiro y fallback

## Costo de errores (métrica de negocio, opción A del PSet 1)
Por reserva intervenida: `utilidad = cancela × efectividad × ingreso − costo`, con efectividad 20 % y costo 10 USD (supuestos; ver `piloto_ab.md`).
- **Falso negativo** (no se interviene y la reserva cancela): se pierde la oportunidad de recuperar `e × ingreso` (≈ 0,2 × 556 ≈ 110 USD en una reserva promedio que cancela).
- **Falso positivo** (se interviene y la reserva no cancela): se pierde el costo del incentivo (10 USD) y se da un beneficio innecesario.
- Con τ = 0,18 el champion tiene recall ≈ 0,97 y precisión ≈ 0,44 en Test: **por diseño se prefiere sobre-ofrecer** (un FN cuesta ≈ 11× un FP). El costo recae en el hotel (margen)
  y los huéspedes marcados reciben una oferta que quizá no necesitaban; no se toman decisiones negativas sobre ellos (no se niega servicio ni se cobra más).
- Consecuencia honesta: el modelo interviene en ≈ 70 % de las reservas y supera a «intervenir en todas» solo por ≈ 9 % de utilidad (en la simulación de 8 lotes: 842 mil vs 771 mil USD; en los lotes 7 y 8, con 35 % de cancelación, la ventaja baja a +3–4 %). Su valor principal frente al proceso actual es seleccionar mejor que la regla.

### Quién asume cada error
| Error | Qué pasa | Quién lo asume |
|---|---|---|
| Falso negativo (no se interviene y la reserva cancela) | Se pierde la oportunidad de recuperar ≈ 110 USD por reserva | Gerencia de ingresos (margen no recuperado) |
| Falso positivo (se interviene y no cancela) | Se gasta el incentivo (10 USD) y se da un beneficio innecesario | Área comercial / margen del hotel; el huésped recibe una oferta que quizá no necesitaba, sin perder servicio |

## Desempeño por subgrupo (`python -m monitoreo.subgrupos` → `docs/subgrupos.csv`)
Se reportan PR-AUC, recall, tasa de ofertas y utilidad por `hotel_nombre`, `tipo_cliente`, `tipo_deposito`, `segmento_mercado`, país (top 10) y rango de lead time.
Criterio: alerta si el recall de un subgrupo con n ≥ 300 es 15 puntos menor que el global o si su tasa de ofertas es < 50 % o > 150 % de la global.
País y canal pueden ser proxies de nacionalidad; la acción (incentivo) no restringe derechos, pero se documenta y se revisa trimestralmente.

### Resultados (conjunto Test, 31.633 reservas; global: recall 0,970, tasa de ofertas 0,698)
- **El criterio marcó 2 subgrupos:** `Contract` (n = 625) y `Offline TA/TO` (n = 3.679), por recibir pocas ofertas (13 % y 29 %). Son **falsas alarmas del criterio**, no un trato injusto:
  cancelan poco (11,5 % y 17,4 %) y el modelo detecta casi todas sus cancelaciones (recall 0,986 y 0,987). Limitación del criterio: compara la tasa de ofertas con la global sin descontar la tasa base de cancelación.
  No se cambió el criterio después de ver los resultados; se declara la limitación y se propone, para la siguiente revisión, comparar la tasa de ofertas con la tasa base del subgrupo.
- **Preocupaciones reales que el criterio no capta:**
  - `Direct` (n = 4.325): es el subgrupo más débil en ambos sentidos. **Recall 0,84** (13 puntos bajo el global; queda a 2 puntos del umbral de 15 y por eso no se marcó), así que el modelo deja pasar 16 de cada 100 cancelaciones; y **precisión 0,20**: se ofrece al 62 % de sus reservas aunque solo cancela el 15 %, es decir cuatro de cada cinco incentivos son innecesarios. Utilidad positiva pero baja (9,3 USD por reserva).
  - `Corporate` (n = 1.233): recall 0,89 (8 puntos bajo el global), utilidad de 3,6 USD por reserva.
  - `Complementary` (n = 197, bajo el mínimo de 300): utilidad **negativa** (−5,3 USD por reserva) con el costo supuesto de 10 USD.
  - Lead time de 0 a 30 días (n = 11.055): PR-AUC 0,507 y recall 0,934, las cancelaciones más difíciles de anticipar y con poco margen para actuar.
  - `Non Refund` (n = 337): cancela el 98 %; peculiaridad del conjunto de datos, ya señalada en PSet 3.
- **País (top 10):** el recall va de 0,935 (Irlanda) a 0,989 (Italia); ninguna nacionalidad queda desatendida. Los PR-AUC no son comparables entre países porque cambia la tasa base (0,25 en Bélgica, 0,38 en Portugal).
  El modelo usa el país como variable, por lo que se mantiene como riesgo de proxy y se revisa cada trimestre.
- **Hotel:** City Hotel recibe más ofertas (78 %) que Resort (48 %), proporcional a su tasa de cancelación (34 % vs 28 %); recall 0,989 vs 0,929.

## Criterios de retiro (≥ 3)
1. Utilidad acumulada del modelo ≤ utilidad de la regla de negocio durante 3 lotes consecutivos.
2. PR-AUC < media−3σ de CV (0,531) **tras** un reentrenamiento aprobado (el reentrenamiento no arregló el problema).
3. Recall < 0,80 en un lote con n ≥ 1.000, o caída de volumen de reservas > 50 % (cambio de negocio).
4. Cambio de política (p. ej. se elimina el depósito no reembolsable) que invalida la distribución aprendida.
5. El piloto A/B estima una efectividad menor que el punto de equilibrio (≈ 4 % con c = 10 USD): la intervención no es rentable, con o sin modelo.

## Fallback demostrado
Interruptor `POST /admin/fallback` (token) → regla de negocio del PSet 3 (*Non Refund* o lead_time > 180), probado en `tests/test_comportamiento.py`.
También se activa solo si el modelo no carga o falla al predecir. Evidencia (2026-11-26): `POST /admin/fallback?activo=true` dejó `/salud` en `estado: degradado`, `fallback_activo: true`; con `activo=false` volvió a `ok` (capturas en el memo).

## Supervisión humana
Aprobación humana obligatoria para promover modelos (tarea `Pause` de Kestra). Las acciones sobre huéspedes las ejecuta personal de reservas; el modelo recomienda, no decide.

## Revisión del juicio humano definido en el PSet 1
En el PSet 1 el gerente de ingresos aprobaba las acciones de depósito/anticipo/sobreventa y el envío de mensajes era automático. Con el comportamiento observado del modelo (marca ≈ 70 % de las reservas y precisión 0,44) se decide: (1) **automáticas**: reconfirmación e incentivo, por ser baratas (10 USD) y no negar servicio al huésped; (2) **aprobación del gerente**: depósitos, anticipos y sobreventa, y toda promoción de un modelo nuevo (pausa de Kestra); (3) revisión humana adicional del subgrupo `Direct` (precisión 0,20), donde se recomienda reducir el incentivo. Cambio justificado: exigir aprobación para cada reserva marcada no es viable con ese volumen.
