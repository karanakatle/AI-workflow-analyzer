from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path
from shutil import which

try:
    import pdfplumber
except Exception:  # pragma: no cover - fallback if dependency is unavailable
    pdfplumber = None

try:
    import pytesseract
    from PIL import Image
except Exception:  # pragma: no cover - fallback if dependency is unavailable
    pytesseract = None
    Image = None


_PDF_NOISE_PATTERNS = (
    r"^%PDF",
    r"^\d+\s+\d+\s+obj\b",
    r"^endobj\b",
    r"^stream\b",
    r"^endstream\b",
    r"^xref\b",
    r"^trailer\b",
    r"^startxref\b",
    r"^/[\w#]+",
    r"^\d{6,}\s+\d+\s+n$",
    r"^\d{6,}\s+\d+\s+f$",
    r"^\[\s*/ICCBased",
    r"^<\?xpacket",
)


def _looks_like_meaningful_text(candidate: str) -> bool:
    if len(candidate) < 8:
        return False
    if any(re.match(pattern, candidate, flags=re.IGNORECASE) for pattern in _PDF_NOISE_PATTERNS):
        return False
    if candidate.count("/") >= 2:
        return False
    alpha_count = sum(1 for char in candidate if char.isalpha())
    digit_count = sum(1 for char in candidate if char.isdigit())
    symbol_count = sum(1 for char in candidate if not char.isalnum() and not char.isspace())
    total = len(candidate)
    if total == 0:
        return False
    if alpha_count / total < 0.35:
        return False
    if symbol_count / total > 0.25:
        return False
    if digit_count > alpha_count:
        return False
    return True


def detect_pdf_type(path: Path) -> str:
    if pdfplumber is not None:
        try:
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages[:3]:
                    text = (page.extract_text() or "").strip()
                    if len(text) > 40:
                        return "text_pdf"
        except Exception:
            pass
    text = extract_text_via_strings(path)
    if len(text.strip()) > 120:
        return "text_pdf"
    return "scanned_or_image_pdf"


def estimate_page_count(path: Path) -> int:
    if pdfplumber is not None:
        try:
            with pdfplumber.open(path) as pdf:
                return max(1, len(pdf.pages))
        except Exception:
            pass
    try:
        raw = path.read_bytes()
    except OSError:
        return 1
    count = len(re.findall(rb"/Type\s*/Page\b", raw))
    return max(1, count)


def extract_text_via_strings(path: Path) -> str:
    try:
        result = subprocess.run(
            ["strings", "-n", "6", str(path)],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return ""
    if result.returncode != 0:
        return ""
    cleaned_lines = []
    for line in result.stdout.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        if re.fullmatch(r"[A-Za-z0-9+/=]{20,}", candidate):
            continue
        if not _looks_like_meaningful_text(candidate):
            continue
        cleaned_lines.append(candidate)
    return "\n".join(cleaned_lines)


def likely_diagram_page(text: str) -> bool:
    stripped = text.strip()
    if not stripped:
        return True
    short_lines = sum(1 for line in stripped.splitlines() if len(line.split()) <= 4)
    total_lines = max(1, len(stripped.splitlines()))
    symbol_hits = sum(stripped.count(sym) for sym in ("->", "=>", "|", "/", "\\"))
    return (short_lines / total_lines) > 0.45 or symbol_hits >= 3


def extract_document_content(path: Path) -> list[dict]:
    if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}:
        text = _ocr_image(path)
        return [
            {
                "page_number": 1,
                "text": text,
                "method": "tesseract_image_ocr" if text.strip() else "tesseract_image_empty",
                "tables": [],
            }
        ]
    if pdfplumber is not None:
        try:
            return _extract_with_pdfplumber(path)
        except Exception:
            pass
    pdftotext_pages = _extract_with_pdftotext(path, estimate_page_count(path))
    if pdftotext_pages:
        return pdftotext_pages
    fallback_text = extract_text_via_strings(path)
    if not fallback_text.strip():
        return []
    return [
        {
            "page_number": 1,
            "text": fallback_text,
            "method": "strings_pdf_fallback",
            "tables": [],
        }
    ]


def _extract_with_pdfplumber(path: Path) -> list[dict]:
    assert pdfplumber is not None
    pages: list[dict] = []
    with pdfplumber.open(path) as pdf:
        for index, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            tables = page.extract_tables() or []
            method = "pdfplumber_text"
            if len(text.strip()) < 40:
                pdftotext_text = _extract_with_pdftotext_page(path, index)
                if len(pdftotext_text.strip()) > len(text.strip()):
                    text = pdftotext_text.strip()
                    method = "pdftotext"
            if not text and pytesseract is not None and Image is not None:
                ocr_text = _ocr_page(path, index)
                if ocr_text.strip():
                    text = ocr_text.strip()
                    method = "tesseract_ocr"
            pages.append(
                {
                    "page_number": index,
                    "text": text,
                    "method": method,
                    "tables": tables,
                }
            )
    return pages


def _ocr_page(path: Path, page_number: int) -> str:
    if pytesseract is None or Image is None:
        return ""
    with tempfile.TemporaryDirectory() as tempdir:
        prefix = Path(tempdir) / "page"
        result = subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-f",
                str(page_number),
                "-l",
                str(page_number),
                str(path),
                str(prefix),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            return ""
        image_path = Path(f"{prefix}-{page_number}.png")
        if not image_path.exists():
            image_path = Path(f"{prefix}-1.png")
        if not image_path.exists():
            return ""
        try:
            with Image.open(image_path) as image:
                normalized = image.convert("RGB")
                return pytesseract.image_to_string(normalized)
        except Exception:
            return ""


def _ocr_image(path: Path) -> str:
    if pytesseract is None or Image is None:
        return ""
    try:
        with Image.open(path) as image:
            normalized = image.convert("RGB")
            return pytesseract.image_to_string(normalized)
    except Exception:
        return ""


def _extract_with_pdftotext(path: Path, page_count: int) -> list[dict]:
    if which("pdftotext") is None:
        return []
    pages = []
    for page_number in range(1, page_count + 1):
        text = _extract_with_pdftotext_page(path, page_number)
        pages.append(
            {
                "page_number": page_number,
                "text": text,
                "method": "pdftotext" if text.strip() else "pdftotext_empty",
                "tables": [],
            }
        )
    return pages


def _extract_with_pdftotext_page(path: Path, page_number: int) -> str:
    if which("pdftotext") is None:
        return ""
    result = subprocess.run(
        [
            "pdftotext",
            "-layout",
            "-f",
            str(page_number),
            "-l",
            str(page_number),
            str(path),
            "-",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return ""
    return result.stdout.strip()
