FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 DATA_DIR=/data TEST_MODE=true
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ /app/
COPY supervisor.py /app/supervisor.py
RUN mkdir -p /data/uploads
EXPOSE 8080 8090
CMD ["python","-u","/app/supervisor.py"]
