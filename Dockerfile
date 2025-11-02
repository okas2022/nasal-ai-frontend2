# Hugging Face Spaces - Docker SDK
FROM python:3.10-slim

ENV PIP_NO_CACHE_DIR=1     PYTHONDONTWRITEBYTECODE=1     PYTHONUNBUFFERED=1

# System deps for opencv/scikit-image
RUN apt-get update && apt-get install -y --no-install-recommends \    libgl1 libglib2.0-0 \    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt /app/
RUN pip install -r requirements.txt

COPY . /app

EXPOSE 7860
CMD [ "uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860" ]
