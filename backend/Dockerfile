# --------------------------------------------------------------------------- #
# CloudThrift Backend - Image légère (python:slim)
# --------------------------------------------------------------------------- #
FROM python:3.12-slim

# Bonnes pratiques Python en conteneur
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# 1) Dépendances d'abord (meilleur cache de layers)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2) Code applicatif
COPY app.py .

# 3) Utilisateur non-root (sécurité)
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

# Sonde de santé conteneur
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health')" || exit 1

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
