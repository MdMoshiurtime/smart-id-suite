\
from __future__ import annotations

import os, re, json, math, tempfile, base64
from dataclasses import dataclass
from typing import List, Tuple, Dict, Any, Optional

import numpy as np
import cv2
from PIL import Image
from dateutil import parser as dateparser
from rapidfuzz import fuzz

try:
    import pytesseract
except Exception:
    pytesseract = None

try:
    import easyocr
except Exception:
    easyocr = None

from .field_patterns import FIELD_LABELS, REGEX, MONTHS

@dataclass
class OCRToken:
    text: str
    conf: float
    bbox: Tuple[int, int, int, int]  # x, y, w, h
    engine: str

# ---------- Preprocessing ----------
def _auto_gamma(img: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
    cl = clahe.apply(l)
    merged = cv2.merge((cl, a, b))
    return cv2.cvtColor(merged, cv2.COLOR_LAB2BGR)

def _deskew(gray: np.ndarray) -> np.ndarray:
    coords = np.column_stack(np.where(gray < 200))
    angle = 0.0
    if coords.size > 0:
        rect = cv2.minAreaRect(coords)
        angle = rect[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
    (h, w) = gray.shape[:2]
    M = cv2.getRotationMatrix2D((w // 2, h // 2), angle, 1.0)
    rotated = cv2.warpAffine(gray, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return rotated

def preprocess(image_path: str) -> np.ndarray:
    image = cv2.imread(image_path)
    if image is None:
        raise FileNotFoundError(f"Could not read image: {image_path}")
    image = _auto_gamma(image)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = _deskew(gray)
    gray = cv2.bilateralFilter(gray, 7, 40, 40)
    bw = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                               cv2.THRESH_BINARY, 31, 11)
    return bw

# ---------- OCR engines ----------
def _tesseract_tokens(img: np.ndarray, min_conf: float = 0.55) -> List[OCRToken]:
    if pytesseract is None:
        raise RuntimeError("pytesseract not installed")
    cfg = "--oem 1 --psm 6 -l ben+eng"
    data = pytesseract.image_to_data(img, config=cfg, output_type=pytesseract.Output.DICT)
    tokens: List[OCRToken] = []
    n = len(data.get("text", []))
    for i in range(n):
        txt = (data["text"][i] or "").strip()
        try:
            conf = float(data.get("conf", [0]*n)[i]) / 100.0
        except Exception:
            conf = 0.0
        if not txt or conf < min_conf:
            continue
        x, y, w, h = int(data["left"][i]), int(data["top"][i]), int(data["width"][i]), int(data["height"][i])
        tokens.append(OCRToken(text=txt, conf=conf, bbox=(x,y,w,h), engine="tesseract"))
    return tokens

def _easyocr_tokens(img_path: str, min_conf: float = 0.55) -> List[OCRToken]:
    if easyocr is None:
        raise RuntimeError("easyocr not installed (PyTorch required)")
    reader = easyocr.Reader(['bn','en'], gpu=False)
    results = reader.readtext(img_path, detail=1)
    tokens: List[OCRToken] = []
    for (bbox_pts, txt, conf) in results:
        if not txt or conf < min_conf:
            continue
        xs = [int(p[0]) for p in bbox_pts]
        ys = [int(p[1]) for p in bbox_pts]
        x,y,w,h = min(xs), min(ys), max(xs)-min(xs), max(ys)-min(ys)
        tokens.append(OCRToken(text=txt.strip(), conf=float(conf), bbox=(x,y,w,h), engine="easyocr"))
    return tokens

def run_ocr(image_path: str, engine: str = "tesseract", min_conf: float = 0.55) -> List[OCRToken]:
    img = preprocess(image_path)
    tokens: List[OCRToken] = []
    if engine in ("tesseract", "both"):
        tokens.extend(_tesseract_tokens(img, min_conf=min_conf))
    if engine in ("easyocr", "both"):
        tokens.extend(_easyocr_tokens(image_path, min_conf=min_conf))
    return tokens

# ---------- Parsing ----------
def _near(a: int, b: int, tol: int = 12) -> bool:
    return abs(a - b) <= tol

def _group_by_line(tokens: List[OCRToken]) -> List[List[OCRToken]]:
    if not tokens:
        return []
    tokens_sorted = sorted(tokens, key=lambda t: (t.bbox[1], t.bbox[0]))
    lines: List[List[OCRToken]] = []
    cur: List[OCRToken] = [tokens_sorted[0]]
    for t in tokens_sorted[1:]:
        if _near(t.bbox[1], cur[-1].bbox[1], tol=14):
            cur.append(t)
        else:
            lines.append(sorted(cur, key=lambda x: x.bbox[0]))
            cur = [t]
    lines.append(sorted(cur, key=lambda x: x.bbox[0]))
    return lines

def _value_right_of_label(line: List[OCRToken], label_ix: int) -> str:
    lx, ly, lw, lh = line[label_ix].bbox
    rhs = [tok.text for tok in line if tok.bbox[0] > lx + lw + 6]
    return " ".join(rhs).strip()

def normalize_date(s: str) -> str:
    s = s.strip()
    try:
        dt = dateparser.parse(s, dayfirst=True, fuzzy=True)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        parts = re.split(r"[-/ ]", s)
        if len(parts) == 3 and parts[1].lower()[:3] in MONTHS:
            d, m, y = parts
            m2 = MONTHS[parts[1].lower()[:3]]
            if len(d) == 1: d = "0" + d
            if len(y) == 2: y = "20" + y
            return f"{y}-{m2}-{d}"
        return s

def parse_fields(tokens: List[OCRToken]) -> Dict[str, Any]:
    lines = _group_by_line(tokens)
    text_all = "\n".join(" ".join([t.text for t in line]) for line in lines)

    def match_label(label_candidates, s: str) -> bool:
        s2 = s.lower()
        for cand in label_candidates:
            if fuzz.partial_ratio(cand.lower(), s2) >= 85:
                return True
        return False

    out: Dict[str, Any] = {
        "name_en": None, "name_bn": None,
        "father_en": None, "father_bn": None,
        "mother_en": None, "mother_bn": None,
        "dob": None, "nid": None
    }
    for line in lines:
        for i,t in enumerate(line):
            if match_label(FIELD_LABELS["name"], t.text):
                val = _value_right_of_label(line, i)
                if re.search(r"[\u0980-\u09FF]", val): out["name_bn"] = val
                else: out["name_en"] = val
        for i,t in enumerate(line):
            if match_label(FIELD_LABELS["father"], t.text):
                val = _value_right_of_label(line, i)
                if re.search(r"[\u0980-\u09FF]", val): out["father_bn"] = val
                else: out["father_en"] = val
        for i,t in enumerate(line):
            if match_label(FIELD_LABELS["mother"], t.text):
                val = _value_right_of_label(line, i)
                if re.search(r"[\u0980-\u09FF]", val): out["mother_bn"] = val
                else: out["mother_en"] = val

    nid_m = re.search(REGEX["nid"], text_all.replace(" ", ""))
    if nid_m:
        nid_raw = nid_m.group(0)
        out["nid"] = re.sub(r"[^0-9]", "", nid_raw)

    dob_m = re.search(REGEX["dob"], text_all)
    if dob_m:
        out["dob"] = normalize_date(dob_m.group(0))

    def avg_conf(val: str) -> float:
        if not val: return 0.0
        vals = []
        for line in lines:
            if val and val.split()[0] in " ".join(t.text for t in line):
                vals.extend([t.conf for t in line])
        if vals: return float(np.mean(vals))
        return 0.6

    out["_confidence"] = {k: avg_conf(out.get(k) or "") for k in out.keys()}
    return out

# ---------- Visualization ----------
def draw_boxes(image_path: str, tokens: List[OCRToken], save_to: str):
    img = preprocess(image_path)
    if len(img.shape) == 2:
        img = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    for t in tokens:
        x,y,w,h = t.bbox
        cv2.rectangle(img, (x,y), (x+w,y+h), (0,255,0), 2)
        label = f"{t.engine}:{t.conf:.2f}"
        cv2.putText(img, label, (x, max(0,y-4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0,0,0), 2)
        cv2.putText(img, label, (x, max(0,y-4)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)
    cv2.imwrite(save_to, img)

def redact(value: Optional[str]) -> Optional[str]:
    if not value: return value
    if re.fullmatch(r"\d{10,17}", value):
        return value[:3] + " " + "*"*6 + " " + value[-4:]
    words = value.split()
    return " ".join(w[0] + "…" if len(w) > 1 else w for w in words)
