FROM python:3.14-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY api/requirements.txt /app/api/requirements.txt
# protobuf>=6.32.1 lo exige el conector de Snowflake; mlflow-skinny 2.17.2 funciona con él (verificado en el PSet 3)
RUN pip install -r /app/api/requirements.txt && pip install "protobuf>=6.32.1,<7"
COPY src /app/src
COPY api /app/api
RUN useradd -m app && chown -R app /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/salud')" || exit 1
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
