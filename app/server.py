\
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import JSONResponse
import tempfile, os, base64, io, json

from nid_ocr.ocr_utils import run_ocr, parse_fields, draw_boxes

app = FastAPI(title="BD NID OCR API", version="1.0.0")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/ocr")
async def ocr_endpoint(
    file: UploadFile = File(...),
    engine: str = Form("tesseract"),
    min_conf: float = Form(0.55),
    draw: bool = Form(False)
):
    # Save upload to a temp file
    suffix = os.path.splitext(file.filename or "upload")[1] or ".jpg"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name

    try:
        tokens = run_ocr(tmp_path, engine=engine, min_conf=min_conf)
        fields = parse_fields(tokens)
        resp = {"fields": fields, "engine": engine, "min_conf": min_conf}

        if draw:
            overlay_path = tmp_path + "_overlay.png"
            draw_boxes(tmp_path, tokens, overlay_path)
            with open(overlay_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("utf-8")
            resp["overlay_base64"] = b64

        return JSONResponse(resp)
    finally:
        try:
            os.remove(tmp_path)
            if os.path.exists(tmp_path + "_overlay.png"):
                os.remove(tmp_path + "_overlay.png")
        except Exception:
            pass
