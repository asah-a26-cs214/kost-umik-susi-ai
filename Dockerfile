FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=7860

WORKDIR /app

# Dependensi sistem minimum untuk numpy/scipy/faiss
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Instal dependensi Python (core + ML ringan tanpa PyTorch)
COPY ai/requirements.txt ai/requirements-hf.txt ./ai/
RUN pip install --upgrade pip && \
    pip install -r ai/requirements.txt -r ai/requirements-hf.txt

# Salin source code & data yang dibutuhkan
COPY ai ./ai
COPY data ./data

# Bangun ulang corpus, index FAISS, dan model ML ke dalam image
RUN python -m ai.src.rag.build_corpus && \
    python -m ai.src.rag.build_index && \
    python -m ai.src.regression.train_price && \
    python -m ai.src.intent.train_intent && \
    python -m ai.src.clustering.train_cluster

# Hugging Face Spaces menjalankan container sebagai user non-root (uid 1000)
RUN useradd -m -u 1000 user && chown -R user:user /app
USER user

EXPOSE 7860

CMD ["sh", "-c", "uvicorn ai.src.serving.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
