# BD NID OCR — Full‑Stack (Bangla + English)

Production‑style OCR for Bangladesh **National ID** (front), with:
- **CLI**: run locally on images
- **FastAPI**: REST API for uploads (`/ocr`)
- **Streamlit**: simple web UI to upload and visualize results
- **Dockerfile**: container with Tesseract + deps

> ⚠️ **Privacy**: This app processes PII. Keep data local. Console output is redacted by default.

---

## 1) System setup

Install **Tesseract** and the Bengali/English models on your system:

- **Ubuntu/Debian**
  ```bash
  sudo apt-get update
  sudo apt-get install -y tesseract-ocr tesseract-ocr-ben tesseract-ocr-eng
  ```
- **macOS (Homebrew)**
  ```bash
  brew install tesseract
  ```
- **Windows**: Install Tesseract (UB Mannheim build). Add it to PATH and make sure `ben.traineddata` is present in `tessdata`.

Verify:
```bash
tesseract --list-langs   # should include: ben, eng
```

## 2) Python env

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

If `easyocr` complains about PyTorch, either switch the engine to **tesseract** or install PyTorch per your environment.

## 3) CLI usage

```bash
python -m nid_ocr.cli --image ./sample/your_nid.jpg --engine tesseract --draw
# options:
#   --engine [tesseract|easyocr|both]   default: tesseract
#   --min_conf 0.55
#   --save_dir ./outputs
#   --draw
#   --no_redact   # prints real values to console (PII!)
```

Outputs:
- `outputs/nid_ocr.json`
- `outputs/nid_ocr_overlay.png` (with `--draw`)

## 4) FastAPI server

```bash
uvicorn app.server:app --host 0.0.0.0 --port 8000
# Then POST to /ocr:
# curl -F "file=@/path/to/nid.jpg" -F "engine=tesseract" -F "draw=true" http://localhost:8000/ocr
```

### Endpoints
- `GET /health` → `{status:"ok"}`
- `POST /ocr` → JSON with fields + confidences; returns base64 overlay if `draw=true`

## 5) Streamlit UI

```bash
streamlit run app/streamlit_app.py
```

Upload an image, select engine, and view the extracted fields + overlay. Download JSON and overlay from the UI.

## 6) Docker

```bash
docker build -t bd-nid-ocr .
docker run --rm -p 8000:8000 -v "$PWD:/app" bd-nid-ocr
# API at http://localhost:8000
```

---

## Notes

- We use **CLAHE + deskew + adaptive threshold** for robust OCR.
- Tesseract defaults: `--oem 1 --psm 6 -l ben+eng`.
- Parser handles Bangla/English labels for Name, Father, Mother, DOB, NID No.
- NID regex accepts 10–17 digits (spaces/hyphens tolerated); DOB regex matches `08 Jul 1982` or `08/07/1982`, etc.