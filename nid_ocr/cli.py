\
import argparse, json, os, sys
from pathlib import Path
from typing import Dict, Any

from .ocr_utils import run_ocr, parse_fields, draw_boxes, redact

def main():
    ap = argparse.ArgumentParser(description="Bangla/English OCR for Bangladesh NID (front)")
    ap.add_argument("--image", required=True, help="Path to image (JPG/PNG/TIFF)")
    ap.add_argument("--engine", default="tesseract", choices=["tesseract","easyocr","both"])
    ap.add_argument("--min_conf", type=float, default=0.55)
    ap.add_argument("--save_dir", default="./outputs")
    ap.add_argument("--draw", action="store_true", help="Save overlay with boxes")
    ap.add_argument("--no_redact", action="store_true", help="Print values without redaction (PII!)")
    args = ap.parse_args()

    os.makedirs(args.save_dir, exist_ok=True)

    tokens = run_ocr(args.image, engine=args.engine, min_conf=args.min_conf)
    fields: Dict[str, Any] = parse_fields(tokens)

    save_json = os.path.join(args.save_dir, "nid_ocr.json")
    printable = {k: (v if args.no_redact else redact(v)) if not k.startswith("_") else v
                 for k, v in fields.items()}
    print(json.dumps(printable, ensure_ascii=False, indent=2))

    with open(save_json, "w", encoding="utf-8") as f:
        json.dump(fields, f, ensure_ascii=False, indent=2)

    if args.draw:
        save_img = os.path.join(args.save_dir, "nid_ocr_overlay.png")
        draw_boxes(args.image, tokens, save_img)
        print(f"[saved] overlay -> {save_img}")
    print(f"[saved] JSON -> {save_json}")

if __name__ == "__main__":
    main()
