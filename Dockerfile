FROM python:3.12-slim

# Create non-root user UID 1000 required by Hugging Face Spaces
RUN useradd -m -u 1000 user
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY --chown=user:user backend ./backend
COPY --chown=user:user frontend ./frontend
RUN mkdir -p /app/data && chown -R user:user /app

USER user
ENV PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////app/data/github_reels.db \
    PORT=7860

EXPOSE 7860

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "7860"]
