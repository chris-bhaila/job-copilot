FROM docker.io/library/python:3.12-slim

# Hugging Face Spaces runs containers as uid 1000
RUN useradd -m -u 1000 user
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY --chown=user:user backend backend
COPY --chown=user:user frontend frontend
RUN mkdir -p backend/data/chroma && chown -R user:user /app

USER user
ENV PYTHONUNBUFFERED=1 HF_HOME=/home/user/.cache/huggingface

# Bake the embedding model into the image so the first request doesn't download it
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

WORKDIR /app/backend
EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860"]
