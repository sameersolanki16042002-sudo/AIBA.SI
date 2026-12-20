FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 AIBA_CLOUD=1 AIBA_DATA_DIR=/app/data
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY aiba ./aiba
COPY static ./static
RUN mkdir -p /app/data
EXPOSE 10000
CMD ["sh", "-c", "exec uvicorn aiba.app:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
