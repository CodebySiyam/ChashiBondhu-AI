# ChashiBondhu AI - production image for Google Cloud Run (CPU only, no GPU).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    CHASHIBONDHU_ROOT=/app \
    HF_HOME=/app/.hf \
    WEB_COOKIE_SECURE=1

WORKDIR /app

# 1) CPU-only torch first (the normal one is ~2 GB of GPU code we don't need)
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# 2) Other packages (cached as long as this file doesn't change)
COPY requirements-deploy.txt .
RUN pip install --no-cache-dir -r requirements-deploy.txt

# 3) Bake the Fosholi search model into the image, so a cold start
#    never waits for a download from Hugging Face.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('intfloat/multilingual-e5-small', device='cpu')"
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1

# 4) App code and data
COPY src ./src
COPY data ./data

# Run as a normal user, not root
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

# Cloud Run gives the port in $PORT (8080 by default)
CMD exec uvicorn chashibondhu.api.main:app --host 0.0.0.0 --port ${PORT:-8080} \
    --proxy-headers --forwarded-allow-ips="*" --workers 1
