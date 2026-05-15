from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pdfplumber


SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
SUPPORTED_TEXT_EXTENSIONS = {".txt", ".csv", ".md", ".json", ".xml"}


def extract_text(filepath: str) -> str:
    path = Path(filepath)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        text = extract_from_pdf(filepath)
        if len(text.strip()) > 50:
            return text
        return extract_from_pdf_ocr(filepath)

    if suffix in SUPPORTED_IMAGE_EXTENSIONS:
        return extract_from_image(filepath)

    if suffix in SUPPORTED_TEXT_EXTENSIONS:
        return extract_from_text_file(filepath)

    raise ValueError(f"Tipo de arquivo nao suportado: {suffix}")


def extract_from_pdf(filepath: str) -> str:
    """Extrai texto de PDF com texto nativo via pdfplumber."""
    text_parts: list[str] = []
    with pdfplumber.open(filepath) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def extract_from_image(filepath: str) -> str:
    """Extrai texto de imagem via EasyOCR."""
    reader = _get_ocr_reader()
    results = reader.readtext(filepath, detail=0, paragraph=True)
    return "\n".join(results)


def extract_from_pdf_ocr(filepath: str) -> str:
    """Converte paginas do PDF em imagem e aplica EasyOCR."""
    import fitz

    reader = _get_ocr_reader()
    all_text: list[str] = []

    with fitz.open(filepath) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=200)
            img_bytes = pix.tobytes("png")
            results = reader.readtext(img_bytes, detail=0, paragraph=True)
            page_text = "\n".join(results)
            if page_text.strip():
                all_text.append(page_text)

    return "\n\n".join(all_text)


def extract_from_text_file(filepath: str) -> str:
    """Le arquivos textuais simples como entrada direta para o modelo local."""
    path = Path(filepath)
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_text(errors="ignore")


@lru_cache(maxsize=1)
def _get_ocr_reader():
    import easyocr

    return easyocr.Reader(["pt", "en"], gpu=False)
