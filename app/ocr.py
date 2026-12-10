"""CPU-only OCR with quality-aware fallback. Does not mutate receipts."""
import logging
import re
from io import BytesIO
from pathlib import Path

import pymupdf
import pytesseract
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

log = logging.getLogger('receipt.ocr')
MAX_PAGES = 5
PSMS = (4, 6, 11)
STORE_RE = re.compile(r'PAMA|PAVI|EUROSPIN|LIDL|SMART|CARTER|WENZHOU', re.I)
MONEY_RE = re.compile(r'\b\d{1,4}[,.]\d{2}\b')
TOTAL_RE = re.compile(r'\b(?:AMOUNT\s*EUR|GRAND\s*TOTAL|TOTAL\s*(?:EUR)?)\b', re.I)

def quality(text):
    """Heuristic score; not a guarantee that individual items are correct."""
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if not lines:
        return -100
    readable = sum(bool(re.search(r'[A-Za-z]{3,}', x)) for x in lines)
    noisy = sum(bool(re.search(r'[^\w\s.,:/()\-\u20ac%&\'\u00d7]', x)) for x in lines)
    amounts = len(MONEY_RE.findall(text))
    return (30 if STORE_RE.search(text[:700]) else 0) + (25 if TOTAL_RE.search(text) else 0) + min(amounts, 15)*4 + min(readable, 25) - noisy*2

def _variants(image):
    image = ImageOps.exif_transpose(image).convert('RGB')
    image.thumbnail((2600, 6000))
    if image.width * image.height > 18_000_000:
        raise ValueError('Image exceeds pixel limit')
    gray = ImageOps.grayscale(image)
    boosted = ImageEnhance.Contrast(ImageOps.autocontrast(gray)).enhance(1.6)
    return [('gray', gray), ('enhanced', boosted.filter(ImageFilter.MedianFilter(3)))]

def _ocr(image, page_no):
    candidates = []
    variants = _variants(image)
    # First pass: cheap, only retry if the result is weak.
    for variant_name, variant in variants:
        for psm in PSMS:
            if candidates and max(s for s, *_ in candidates) >= 95:
                break
            try:
                text = pytesseract.image_to_string(variant, lang='eng', config=f'--psm {psm}', timeout=30)
            except RuntimeError as exc:
                log.warning('page=%s variant=%s psm=%s OCR timeout/failure: %s', page_no, variant_name, psm, exc)
                continue
            score = quality(text)
            log.info('page=%s method=tesseract variant=%s psm=%s chars=%s score=%s', page_no, variant_name, psm, len(text), score)
            candidates.append((score, f'{variant_name}/psm{psm}', text))
        if candidates and max(s for s, *_ in candidates) >= 95:
            break
    if not candidates:
        raise ValueError('All OCR attempts failed')
    return max(candidates, key=lambda x: x[0])

def extract_file(receipt_id):
    matches = [p for p in Path('/data/uploads').glob(f'{receipt_id}.*') if p.suffix.lower() in ('.pdf','.jpg','.png')]
    if not matches:
        raise FileNotFoundError('Uploaded receipt not found')
    path = matches[0]
    outputs = []
    if path.suffix.lower() == '.pdf':
        with pymupdf.open(path) as doc:
            if doc.page_count > MAX_PAGES:
                raise ValueError('PDF exceeds five-page limit')
            for i, page in enumerate(doc, 1):
                native = page.get_text('text')
                native_score = quality(native)
                log.info('page=%s method=embedded chars=%s score=%s', i, len(native), native_score)
                # Native text can be garbled even if long; validate before accepting.
                if native_score >= 95:
                    outputs.append(native)
                    continue
                pix = page.get_pixmap(matrix=pymupdf.Matrix(2,2), alpha=False)
                with Image.open(BytesIO(pix.tobytes('png'))) as image:
                    ocr_score, method, ocr_text = _ocr(image, i)
                if native_score >= ocr_score:
                    log.info('page=%s selected=embedded score=%s', i, native_score)
                    outputs.append(native)
                else:
                    log.info('page=%s selected=%s score=%s', i, method, ocr_score)
                    outputs.append(ocr_text)
    else:
        with Image.open(path) as image:
            score, method, text = _ocr(image, 1)
            log.info('page=1 selected=%s score=%s', method, score)
            outputs.append(text)
    return '\n'.join(outputs)
