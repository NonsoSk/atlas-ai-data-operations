FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 ATLAS_SYSTEM_PYTHON=1 ATLAS_CONTAINER=1 ATLAS_DATA_DIR=/data
WORKDIR /app
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock && useradd --uid 10001 --create-home atlas && mkdir /data && chown atlas /data
COPY . .
USER atlas
EXPOSE 8765
HEALTHCHECK --interval=20s --start-period=90s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health',timeout=3)"
ENTRYPOINT ["python","atlasctl.py","serve","--name","demo"]
