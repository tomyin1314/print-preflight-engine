FROM python:3.12-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    INKCAP_DATA_DIR=/data

RUN apt-get update && apt-get install -y --no-install-recommends \
      ghostscript \
      qpdf \
      liblcms2-2 \
      libjpeg62-turbo \
      curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/inkcap

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY preflight_engine.py ./
COPY profiles ./profiles
COPY app ./app

RUN useradd --create-home --uid 10001 inkcap \
    && mkdir -p /data \
    && chown -R inkcap:inkcap /data /srv/inkcap

USER inkcap

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
