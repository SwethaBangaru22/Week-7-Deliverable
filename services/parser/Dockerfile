# Python 3.12: widest wheel coverage for torch / spaCy / GLiNER on Linux.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/srv/hf-cache

WORKDIR /srv

# CPU-only torch keeps the image ~1.5 GB smaller than the default CUDA build.
RUN pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu

COPY pyproject.toml ./
COPY app ./app
COPY data ./data
RUN pip install .

# Bake model weights into the image: no cold-start download, works offline.
RUN python -c "from app.embed import warmup; warmup()"

RUN useradd --create-home parser && chown -R parser /srv/hf-cache
USER parser
ENV HF_HUB_OFFLINE=1

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
