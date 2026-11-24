# Kestra + Python 3.14 con las dependencias del proyecto, para que las tareas (simular, monitorear, reentrenar)
# corran con el mismo código y versiones que la API.  Construir con `docker compose build kestra`.
# El Python del sistema de la imagen de Kestra es antiguo y no admite pandas 3 / numpy 2.5, por eso se usa `uv`
# para descargar un Python 3.14 y crear el entorno virtual; los paquetes se instalan con pip (uv no resuelve el
# conflicto de protobuf entre mlflow-skinny y el conector de Snowflake).
FROM kestra/kestra:v0.20.11
USER root
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.9.0 /uv /usr/local/bin/uv
COPY requirements.txt /tmp/requirements.txt
# Se omiten paquetes que no usan los flujos (notebooks, dashboard, tests).
# Orden de instalación igual al del entorno local: mlflow-skinny exige protobuf<6 y el conector de Snowflake
# protobuf>=6.32, así que se instala por separado y se fuerza protobuf al final (si no, pip retrocede por versiones).
RUN grep -v -i -E '^(jupyter|ipykernel|streamlit|pytest|plotly|mlflow-skinny)' /tmp/requirements.txt > /tmp/req_kestra.txt \
    && UV_PYTHON_INSTALL_DIR=/opt/python uv venv --seed --python 3.14 /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir -r /tmp/req_kestra.txt \
    && /opt/venv/bin/pip install --no-cache-dir mlflow-skinny==2.17.2 \
    && /opt/venv/bin/pip install --no-cache-dir "protobuf>=6.32.1,<7" \
    && chmod -R a+rX /opt/python /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"
