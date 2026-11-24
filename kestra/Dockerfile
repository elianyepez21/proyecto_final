# Kestra + Python con las dependencias del proyecto, para que las tareas (simular, monitorear, reentrenar)
# corran con el mismo código y versiones que la API.  NOTA: construir con `docker compose build kestra`.
FROM kestra/kestra:v0.20.11
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-venv python3-pip curl \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt \
    && /opt/venv/bin/pip install --no-cache-dir "protobuf>=6.32.1,<7"
ENV PATH="/opt/venv/bin:${PATH}"
