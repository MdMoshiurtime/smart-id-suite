FROM python:3.11-slim

# Install Tesseract + language packs
RUN apt-get update && apt-get install -y --no-install-recommends     tesseract-ocr tesseract-ocr-ben tesseract-ocr-eng libgl1 libglib2.0-0 &&     rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY nid_ocr ./nid_ocr
COPY app ./app
COPY README.md ./

EXPOSE 8000
CMD ["uvicorn", "app.server:app", "--host", "0.0.0.0", "--port", "8000"]
