# Wasl backend: FastAPI + RAG pipeline. Build context is the repository root (see docker-compose.yml).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf

WORKDIR /app

# CPU-only PyTorch first. The default Linux wheel bundles CUDA and adds about 2 GB; we have no GPU.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt requirements-rag.txt ./
RUN pip install -r requirements-rag.txt

# Download the meaning-search model now, so the running container needs no internet for it.
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"

COPY backend backend
COPY rag rag
COPY scripts scripts
COPY data data

# The database is built from data/raw here, once, and never changes while the container runs.
RUN python scripts/build_db.py

# Run as a normal user. .llm_cache and logs are writable (compose mounts volumes there).
RUN useradd --create-home --uid 1000 wasl \
    && mkdir -p .llm_cache logs \
    && chown -R wasl:wasl .llm_cache logs
USER wasl

# The model is already downloaded; never reach out to Hugging Face at run time.
ENV WASL_RETRIEVER=minilm \
    HF_HUB_OFFLINE=1

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=40s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)"

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
