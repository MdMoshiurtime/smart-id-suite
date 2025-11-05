\
import json, os, io, base64, tempfile
import streamlit as st
from PIL import Image

from nid_ocr.ocr_utils import run_ocr, parse_fields, draw_boxes, redact

st.set_page_config(page_title="BD NID OCR", layout="centered")
st.title("🇧🇩 BD NID OCR (Bangla + English)")

st.caption("Upload a Bangladesh National ID (front). The app runs locally and does not upload your image elsewhere.")

with st.sidebar:
    engine = st.selectbox("OCR Engine", ["tesseract", "easyocr", "both"], index=0)
    min_conf = st.slider("Min Confidence", 0.0, 1.0, 0.55, 0.01)
    draw = st.checkbox("Generate overlay", True)
    no_redact = st.checkbox("Show real values (PII!)", False)

file = st.file_uploader("Choose an image", type=["jpg","jpeg","png","tif","tiff"])
run_btn = st.button("Run OCR", disabled=(file is None))

if run_btn and file is not None:
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
        tmp.write(file.read())
        img_path = tmp.name
    try:
        with st.spinner("Processing..."):
            tokens = run_ocr(img_path, engine=engine, min_conf=min_conf)
            fields = parse_fields(tokens)

        st.subheader("Extracted Fields")
        preview = {k: (v if no_redact else redact(v)) if not k.startswith("_") else v for k,v in fields.items()}
        st.json(preview)

        json_bytes = json.dumps(fields, ensure_ascii=False, indent=2).encode("utf-8")
        st.download_button("Download JSON", data=json_bytes, file_name="nid_ocr.json", mime="application/json")

        if draw:
            overlay_path = img_path + "_overlay.png"
            draw_boxes(img_path, tokens, overlay_path)
            st.image(overlay_path, caption="Overlay", use_column_width=True)
            with open(overlay_path, "rb") as f:
                st.download_button("Download Overlay", data=f, file_name="nid_ocr_overlay.png", mime="image/png")
    finally:
        try:
            os.remove(img_path)
            if os.path.exists(img_path + "_overlay.png"):
                os.remove(img_path + "_overlay.png")
        except Exception:
            pass
