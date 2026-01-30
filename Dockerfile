FROM python:3.10-slim
#FROM pytorch/pytorch:2.0.1-cpu

ENV DEBIAN_FRONTEND=noninteractive
ENV EASYOCR_MODULE_PATH=/models
ENV EASYOCR_CACHE_DIR=/models
ENV TORCH_HOME=/models

# Para ver los logs en tiempo real
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y \
    poppler-utils \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .

# Instalar PyTorch CPU DESDE WHEELS OFICIALES
RUN pip install --no-cache-dir \
    torch torchvision \
    --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir -r requirements.txt

RUN python - <<EOF
import easyocr
easyocr.Reader(['es', 'en'], gpu=False)
EOF

COPY app.py main.py ./

COPY data ./data

EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--theme.base=dark"]
