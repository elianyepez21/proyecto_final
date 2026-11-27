"""Agrega a .env las variables SECRET_<NOMBRE> (valor en base64) que Kestra OSS lee como secretos.
Uso: python scripts/secretos_kestra.py   (idempotente; no imprime valores)"""
import base64
from pathlib import Path

CLAVES = ["SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD", "SNOWFLAKE_ROLE", "SNOWFLAKE_WAREHOUSE", "SNOWFLAKE_DATABASE", "ADMIN_TOKEN"]
env = Path(".env")
lineas = env.read_text(encoding="utf-8").splitlines()
valores = dict(l.split("=", 1) for l in lineas if "=" in l and not l.startswith("#"))
nuevas = [f"SECRET_{k}={base64.b64encode(valores[k].encode()).decode()}" for k in CLAVES
          if k in valores and f"SECRET_{k}" not in valores]
if nuevas:
    env.write_text("\n".join(lineas + [""] + nuevas) + "\n", encoding="utf-8")
print(f"{len(nuevas)} secretos agregados a .env")
