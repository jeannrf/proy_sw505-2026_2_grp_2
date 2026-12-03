FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TZ=America/Lima

WORKDIR /srv

COPY pyproject.toml ./
# Instala solo las dependencias (el código se copia después para aprovechar la caché de capas)
RUN mkdir app && touch app/__init__.py && pip install . && pip uninstall -y simulif-api && rm -rf app

COPY app ./app

RUN useradd --system --uid 10001 simulif
USER simulif

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
