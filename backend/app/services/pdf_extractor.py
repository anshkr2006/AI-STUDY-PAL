"""PDF text extraction service using PyMuPDF with optional OCR fallback."""

from dataclasses import dataclass
import shutil


@dataclass
class PdfExtractionResult:
    """Structured result of extracting text from a PDF file."""

    page_count: int
    pages: list[dict[str, object]]
    extraction_status: str
    extraction_error: str | None
    ocr_used: bool


def _try_ocr_page(page) -> str | None:
    """Attempt OCR on a scanned PDF page if pytesseract and Tesseract are available."""
    if not shutil.which("tesseract"):
        return None
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        return None

    try:
        pix = page.get_pixmap(dpi=200)
        mode = "RGBA" if pix.alpha else "RGB"
        img = Image.frombytes(mode, [pix.width, pix.height], pix.samples)
        return pytesseract.image_to_string(img) or ""
    except Exception:
        return None


def extract_pdf_pages(file_path: str) -> PdfExtractionResult:
    """Extract text from each page of a PDF, preserving 1-based page numbers."""
    try:
        import pymupdf
    except ImportError as exc:
        return PdfExtractionResult(
            page_count=0,
            pages=[],
            extraction_status="failed",
            extraction_error=f"PyMuPDF is not available: {exc}",
            ocr_used=False,
        )

    try:
        doc = pymupdf.open(file_path)
    except Exception:
        return PdfExtractionResult(
            page_count=0,
            pages=[],
            extraction_status="failed",
            extraction_error="Unable to parse PDF file. The file may be corrupted or encrypted.",
            ocr_used=False,
        )

    pages: list[dict[str, object]] = []
    ocr_used = False
    empty_pages = 0

    try:
        if doc.is_encrypted:
            return PdfExtractionResult(
                page_count=len(doc),
                pages=[],
                extraction_status="failed",
                extraction_error="Encrypted or password-protected PDFs cannot be extracted.",
                ocr_used=False,
            )

        page_count = len(doc)
        for index in range(page_count):
            page = doc[index]
            raw_text = page.get_text("text") or ""
            cleaned = raw_text.strip()

            if not cleaned:
                ocr_text = _try_ocr_page(page)
                if ocr_text is not None and ocr_text.strip():
                    cleaned = ocr_text.strip()
                    ocr_used = True

            if not cleaned:
                empty_pages += 1

            pages.append(
                {
                    "page_number": index + 1,
                    "text_content": cleaned,
                    "char_count": len(cleaned),
                }
            )
    finally:
        doc.close()

    if page_count == 0:
        return PdfExtractionResult(
            page_count=0,
            pages=[],
            extraction_status="failed",
            extraction_error="PDF contains zero pages.",
            ocr_used=False,
        )

    if empty_pages == page_count:
        return PdfExtractionResult(
            page_count=page_count,
            pages=pages,
            extraction_status="partial",
            extraction_error=(
                "No selectable text found (likely a scanned PDF). "
                "Install Tesseract OCR to extract text from scanned pages."
            ),
            ocr_used=ocr_used,
        )

    if empty_pages > 0:
        return PdfExtractionResult(
            page_count=page_count,
            pages=pages,
            extraction_status="partial",
            extraction_error=(
                f"{empty_pages} of {page_count} page(s) had no extractable text."
            ),
            ocr_used=ocr_used,
        )

    return PdfExtractionResult(
        page_count=page_count,
        pages=pages,
        extraction_status="completed",
        extraction_error=None,
        ocr_used=ocr_used,
    )
