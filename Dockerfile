FROM python:3.12-slim

# Create non-root runtime user
RUN useradd -m -u 1000 appuser
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

COPY --chown=appuser:appuser backend ./backend
COPY --chown=appuser:appuser frontend ./frontend
RUN mkdir -p /app/data && chown -R appuser:appuser /app

USER appuser
ENV PYTHONUNBUFFERED=1 \
    DATABASE_URL=sqlite:////app/data/github_reels.db \
    PORT=8000

EXPOSE 8000

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
