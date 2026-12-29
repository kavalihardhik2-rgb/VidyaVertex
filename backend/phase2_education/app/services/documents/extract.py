"""Text extraction from uploaded PDF, DOCX and TXT files.

Files are processed in memory and never written to disk or stored. The extraction report records exactly
which pages produced text so the summary never claims to cover pages that were not read.
"""
from __future__ import annotations

import io
import logging
import shutil
import zipfile
from dataclasses import asdict, dataclass, field
from functools import lru_cache

from vidya_shared.settings import get_settings
from vidya_shared.errors import AppError

log = logging.getLogger("vidya.documents")
MIN_PAGE_CHARS = 25  # a page with less text than this is treated as having no extractable text
OCR_LANG_PREFERENCE = ["eng", "hin", "kan", "tel"]


@dataclass
class ExtractionReport:
    file_name: str
    file_type: str
    pages_total: int | None = None
    pages_processed: int | None = None
    pages_with_text: list[int] = field(default_factory=list)
    pages_ocr: list[int] = field(default_factory=list)
    pages_without_text: list[int] = field(default_factory=list)
    characters: int = 0
    truncated: bool = False
    ocr_available: bool = False
    ocr_languages: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@lru_cache(maxsize=1)
def ocr_capability() -> tuple[bool, tuple[str, ...]]:
    """(available, languages). OCR needs the pytesseract package AND the tesseract program."""
    if not get_settings().ocr_enabled or shutil.which("tesseract") is None:
        return False, ()
    try:
        import pytesseract

        langs = set(pytesseract.get_languages(config=""))
    except Exception:  # pragma: no cover
        return False, ()
    chosen = tuple(lang for lang in OCR_LANG_PREFERENCE if lang in langs)
    return (bool(chosen), chosen)


MAX_OCR_SIDE_PX = 4000  # longest side of the image sent to OCR; bigger pages are scaled down


def ocr_render_scale(width_pt: float, height_pt: float, preferred: float = 2.5) -> float:
    """Scale for rendering a page for OCR, capped so a huge page cannot allocate gigabytes of memory."""
    longest = max(width_pt, height_pt, 1.0)
    return max(0.05, min(preferred, MAX_OCR_SIDE_PX / longest))


def _ocr_page(page) -> str:
    import pytesseract

    _, langs = ocr_capability()
    width, height = page.get_size()
    image = page.render(scale=ocr_render_scale(width, height)).to_pil()
    return pytesseract.image_to_string(image, lang="+".join(langs), timeout=60)


def extract_pdf(data: bytes, file_name: str) -> tuple[str, ExtractionReport]:
    import pypdfium2 as pdfium

    s = get_settings()
    rep = ExtractionReport(file_name=file_name, file_type="pdf")
    ocr_ok, ocr_langs = ocr_capability()
    rep.ocr_available, rep.ocr_languages = ocr_ok, list(ocr_langs)
    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as exc:
        msg = str(exc).lower()
        if "password" in msg:
            raise AppError("pdf_encrypted", "This PDF is password-protected. Remove the password and upload it again.", 422)
        raise AppError("pdf_unreadable", "This PDF could not be opened. It may be damaged.", 422)

    total = len(pdf)
    rep.pages_total = total
    limit = min(total, s.max_document_pages)
    if total > limit:
        rep.truncated = True
        rep.warnings.append(f"Only the first {limit} of {total} pages were processed (page limit).")

    parts: list[str] = []
    chars = 0
    ocr_used = 0
    for i in range(limit):
        page_no = i + 1
        page = pdf[i]
        try:
            text = page.get_textpage().get_text_range() or ""
        except Exception:
            text = ""
        text = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        if len(text) < MIN_PAGE_CHARS and ocr_ok and ocr_used < s.max_ocr_pages:
            try:
                ocr_text = _ocr_page(page).strip()
                ocr_used += 1
                if len(ocr_text) >= MIN_PAGE_CHARS:
                    text = ocr_text
                    rep.pages_ocr.append(page_no)
            except Exception as exc:  # pragma: no cover
                log.warning("OCR failed on page %s: %s", page_no, type(exc).__name__)
        if len(text) < MIN_PAGE_CHARS:
            rep.pages_without_text.append(page_no)
            continue
        if chars + len(text) > s.max_document_chars:
            remaining = s.max_document_chars - chars
            if remaining > 500:
                parts.append(f"[Page {page_no}]\n{text[:remaining]}")
                rep.pages_with_text.append(page_no)
            rep.truncated = True
            rep.warnings.append(
                f"The document is longer than the {s.max_document_chars:,}-character limit; processing stopped at "
                f"page {page_no}.")
            rep.pages_processed = page_no
            break
        parts.append(f"[Page {page_no}]\n{text}")
        rep.pages_with_text.append(page_no)
        chars += len(text)
    else:
        rep.pages_processed = limit
    pdf.close()

    if rep.pages_without_text:
        if not ocr_ok:
            rep.warnings.append(
                f"{len(rep.pages_without_text)} page(s) had no selectable text (likely scanned images) and were "
                "skipped because OCR is not installed on the server: pages " + _ranges(rep.pages_without_text) + ".")
        else:
            rep.warnings.append("No readable text was found on pages " + _ranges(rep.pages_without_text) + ".")
    if rep.pages_ocr:
        rep.warnings.append("Pages " + _ranges(rep.pages_ocr) + " were read with OCR; OCR text can contain errors.")
    full = "\n\n".join(parts)
    rep.characters = len(full)
    return full, rep


MAX_DOCX_UNPACKED_MB = 60  # total size of all parts inside the .docx once unzipped


def _check_zip_size(data: bytes) -> None:
    """Reject 'zip bombs': small .docx files that expand to hundreds of MB and exhaust memory."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            total = sum(i.file_size for i in z.infolist())
    except zipfile.BadZipFile:
        raise AppError("docx_unreadable", "This Word document could not be opened. Save it as .docx and try again.", 422)
    if total > MAX_DOCX_UNPACKED_MB * 1024 * 1024:
        raise AppError("docx_too_large", f"This Word document is too large once unpacked (over {MAX_DOCX_UNPACKED_MB} MB). "
                       "Split it into smaller files or save it as PDF.", 413)


def _docx_blocks(document):
    """Yield paragraphs and tables in the order they appear in the document body."""
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    body = document.element.body
    for child in body.iterchildren():
        tag = child.tag.rsplit("}", 1)[-1]
        if tag == "p":
            yield Paragraph(child, document)
        elif tag == "tbl":
            yield Table(child, document)


def extract_docx(data: bytes, file_name: str) -> tuple[str, ExtractionReport]:
    import docx  # python-docx
    from docx.table import Table

    s = get_settings()
    rep = ExtractionReport(file_name=file_name, file_type="docx")
    _check_zip_size(data)
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception:
        raise AppError("docx_unreadable", "This Word document could not be opened. Save it as .docx and try again.", 422)

    lines: list[str] = []
    for block in _docx_blocks(document):
        if isinstance(block, Table):
            for row in block.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    lines.append(" | ".join(dict.fromkeys(cells)))
            continue
        para = block
        text = para.text.strip()
        if not text:
            continue
        style = (para.style.name if para.style is not None else "") or ""
        if style.lower().startswith("heading") or style.lower() == "title":
            level = "".join(ch for ch in style if ch.isdigit()) or "1"
            lines.append("#" * min(int(level) + 1, 4) + " " + text)
        elif style.lower().startswith("list"):
            lines.append("- " + text)
        else:
            lines.append(text)
    full = "\n\n".join(lines)
    if len(full) > s.max_document_chars:
        full = full[: s.max_document_chars]
        rep.truncated = True
        rep.warnings.append(f"The document is longer than the {s.max_document_chars:,}-character limit; only the "
                            "first part was processed.")
    if not full.strip():
        rep.warnings.append("No text was found in this document (it may only contain images).")
    rep.characters = len(full)
    return full, rep


def extract_txt(data: bytes, file_name: str) -> tuple[str, ExtractionReport]:
    s = get_settings()
    rep = ExtractionReport(file_name=file_name, file_type="txt")
    # UTF-16 is used only when the file starts with a UTF-16 byte-order mark. Guessing UTF-16 for other files
    # turns ordinary Windows text into meaningless characters instead of a clear error.
    try:
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
            text = data.decode("utf-16")
        else:
            text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AppError("txt_unreadable", "This text file is not saved as UTF-8. In Notepad choose File > Save as and "
                       "set Encoding to UTF-8, then upload it again.", 422)
    if len(text) > s.max_document_chars:
        text = text[: s.max_document_chars]
        rep.truncated = True
        rep.warnings.append(f"Only the first {s.max_document_chars:,} characters were processed.")
    rep.characters = len(text)
    return text.strip(), rep


def detect_type(data: bytes, file_name: str) -> str:
    name = (file_name or "").lower()
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:2] == b"PK":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if "word/document.xml" in z.namelist():
                    return "docx"
        except zipfile.BadZipFile:
            pass
    if name.endswith(".doc"):
        raise AppError("unsupported_file", "Old .doc files are not supported. Save the file as .docx or PDF.", 415)
    if name.endswith(".txt") or name.endswith(".md"):
        return "txt"
    raise AppError("unsupported_file", "Unsupported file. Upload a PDF, DOCX or TXT file.", 415)


def extract_document(data: bytes, file_name: str) -> tuple[str, ExtractionReport]:
    s = get_settings()
    if not data:
        raise AppError("empty_file", "The uploaded file is empty.", 422)
    if len(data) > s.max_upload_mb * 1024 * 1024:
        raise AppError("file_too_large", f"The file is larger than {s.max_upload_mb} MB.", 413)
    kind = detect_type(data, file_name)
    return {"pdf": extract_pdf, "docx": extract_docx, "txt": extract_txt}[kind](data, file_name)


def _ranges(nums: list[int]) -> str:
    if not nums:
        return ""
    out, start, prev = [], nums[0], nums[0]
    for n in nums[1:] + [None]:
        if n is not None and n == prev + 1:
            prev = n
            continue
        out.append(f"{start}" if start == prev else f"{start}-{prev}")
        if n is not None:
            start = prev = n
    return ", ".join(out)
