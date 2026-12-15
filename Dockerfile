FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY sfMuniCentralReader ./sfMuniCentralReader
RUN pip install --no-cache-dir .
ENV DATA_DIR=/data PYTHONUNBUFFERED=1
VOLUME /data
CMD ["sfMuniCentralReader", "run"]
