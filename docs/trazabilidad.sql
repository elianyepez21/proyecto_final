-- De una predicción al modelo, run y snapshot de datos.  ID_EXTERNO = booking_key de la OBT.
SELECT p.PREDICCION_ID, p.TS_UTC, p.ID_EXTERNO, p.LOTE_ID, p.MODELO_NOMBRE, p.MODELO_VERSION, p.RUN_ID, p.DATASET_HASH,
       p.PROBABILIDAD, p.UMBRAL, p.ACCION, p.MOTOR
FROM HOTELS_DB.PROD.PREDICCIONES p
WHERE p.ID_EXTERNO = '<booking_key>'
ORDER BY p.TS_UTC DESC;
-- Luego: MLflow UI > run RUN_ID (params, métricas, tags dataset_hash y commit_git; commit_git -> git show <hash> en el repo) y
SELECT * FROM HOTELS_DB.OBT.OBT_RESERVAS WHERE BOOKING_KEY = '<booking_key>';   -- fila de origen (Gold, PSet 2)
