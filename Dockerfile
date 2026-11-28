FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=7860
WORKDIR /app
RUN pip install --no-cache-dir \
    'pydantic==2.14.4' 'pyyaml==6.0.4' 'fastapi==0.165.0' \
    'uvicorn[standard]==0.54.0' 'numpy==2.5.5' 'scipy==1.18.1' \
    'scikit-learn==1.9.1' 'sklearn-crfsuite==0.5.0' 'networkx==3.7' \
    && useradd --create-home --uid 1000 app
COPY farhang/ farhang/
COPY api/ api/
COPY web/ web/
COPY config/ config/
COPY packs/ packs/
COPY models/ models/
COPY scripts/fetch_models.py scripts/fetch_models.py
RUN python scripts/fetch_models.py && mkdir -p /app/state && chown app:app /app/state
USER app
EXPOSE 7860
HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:' + os.environ.get('PORT', '7860') + '/health', timeout=3).close()" || exit 1
CMD ["sh", "-c", "exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
