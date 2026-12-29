"""Real extraction tests on generated PDF / DOCX / scanned-image PDF files."""
import io

import docx
import pytest
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from vidya_shared.settings import reset_settings
from app.services.documents import extract as ex
from vidya_shared.chunking import chunk_text

PAGE_TEXT = [
    "Chapter 1: Motion. An object is in motion when its position changes with time. Speed is distance travelled per unit time.",
    "Chapter 2: Force. A force is a push or a pull. Force can change the speed, direction or shape of an object.",
]


def make_text_pdf(pages=PAGE_TEXT) -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    for text in pages:
        y = 800
        for i in range(0, len(text), 80):
            c.drawString(40, y, text[i : i + 80])
            y -= 18
        c.showPage()
    c.save()
    return buf.getvalue()


def make_scanned_pdf() -> bytes:
    """A PDF whose single page is only an image of text (like a scan): no selectable text."""
    img = Image.new("RGB", (1400, 500), "white")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 44)
    except OSError:
        font = ImageFont.load_default()
    d.text((40, 60), "Plants make their food by photosynthesis.", fill="black", font=font)
    d.text((40, 160), "Sunlight, water and carbon dioxide are needed.", fill="black", font=font)
    pdf_buf = io.BytesIO()
    img.save(pdf_buf, format="PDF", resolution=150)
    return pdf_buf.getvalue()


def make_docx() -> bytes:
    d = docx.Document()
    d.add_heading("Acids and Bases", level=1)
    d.add_paragraph("Acids taste sour and turn blue litmus red.")
    d.add_paragraph("Bases taste bitter and feel soapy.", style="List Bullet")
    t = d.add_table(rows=1, cols=2)
    t.rows[0].cells[0].text, t.rows[0].cells[1].text = "Acid", "Vinegar"
    buf = io.BytesIO()
    d.save(buf)
    return buf.getvalue()


def test_pdf_text_extraction():
    text, rep = ex.extract_document(make_text_pdf(), "science.pdf")
    assert "position changes with time" in text and "push or a pull" in text
    assert rep.pages_total == 2 and rep.pages_with_text == [1, 2] and not rep.pages_without_text
    assert "[Page 1]" in text


def test_docx_extraction_keeps_headings_lists_tables():
    text, rep = ex.extract_document(make_docx(), "chem.docx")
    assert "## Acids and Bases" in text
    assert "- Bases taste bitter" in text
    assert "Acid | Vinegar" in text
    assert rep.file_type == "docx" and rep.characters == len(text)


def test_scanned_pdf_without_ocr_is_reported(monkeypatch):
    monkeypatch.setattr(ex, "ocr_capability", lambda: (False, ()))
    text, rep = ex.extract_document(make_scanned_pdf(), "scan.pdf")
    assert text == ""
    assert rep.pages_without_text == [1]
    assert any("OCR is not installed" in w for w in rep.warnings)


@pytest.mark.skipif(not ex.ocr_capability()[0], reason="tesseract not installed")
def test_scanned_pdf_with_ocr():
    text, rep = ex.extract_document(make_scanned_pdf(), "scan.pdf")
    assert rep.pages_ocr == [1]
    assert "photosynthesis" in text.lower()
    assert any("OCR" in w for w in rep.warnings)


def test_scanned_pdf_endpoint_refuses_to_summarise(client, fake, monkeypatch):
    monkeypatch.setattr(ex, "ocr_capability", lambda: (False, ()))
    r = client.post("/api/summarize/document", files={"file": ("scan.pdf", make_scanned_pdf(), "application/pdf")},
                    data={"format": "short", "output_language": "en", "grade": "8"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "no_text_found"
    assert not fake.calls  # never asked the AI to "summarise" nothing


def test_document_endpoint_pdf(client, fake):
    fake.queue.append("## Motion and Force\n- Speed = distance / time")
    r = client.post("/api/summarize/document", files={"file": ("science.pdf", make_text_pdf(), "application/pdf")},
                    data={"format": "key_points", "output_language": "hi", "grade": "6"})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["extraction"]["pages_with_text"] == [1, 2]
    assert "push or a pull" in fake.calls[0]["messages"][0].content


def test_unsupported_and_fake_files(client):
    r = client.post("/api/documents/extract", files={"file": ("x.exe", b"MZ\x90\x00", "application/octet-stream")})
    assert r.status_code == 415
    r = client.post("/api/documents/extract", files={"file": ("fake.pdf", b"not really a pdf", "application/pdf")})
    assert r.status_code == 415
    r = client.post("/api/documents/extract", files={"file": ("old.doc", b"\xd0\xcf\x11\xe0", "application/msword")})
    assert r.status_code == 415 and ".docx" in r.json()["error"]["message"]


def test_upload_size_limit(client, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    reset_settings()
    try:
        r = client.post("/api/documents/extract", files={"file": ("big.txt", b"a" * (1024 * 1024 + 10), "text/plain")})
        assert r.status_code == 413
    finally:
        monkeypatch.delenv("MAX_UPLOAD_MB")
        reset_settings()


def test_page_limit_truncation(monkeypatch):
    monkeypatch.setenv("MAX_DOCUMENT_PAGES", "1")
    reset_settings()
    try:
        text, rep = ex.extract_document(make_text_pdf(), "s.pdf")
        assert rep.truncated and rep.pages_with_text == [1] and "push or a pull" not in text
        assert any("first 1 of 2" in w for w in rep.warnings)
    finally:
        monkeypatch.delenv("MAX_DOCUMENT_PAGES")
        reset_settings()


def test_chunking_preserves_all_text_and_headings():
    text = "\n\n".join(f"## Part {i}\n" + ("Sentence number %d is here. " % i) * 60 for i in range(6))
    chunks = chunk_text(text, 3000)
    assert len(chunks) > 1 and all(len(c) <= 3200 for c in chunks)
    joined = "\n\n".join(chunks)
    for i in range(6):
        assert f"## Part {i}" in joined
    assert any(c.startswith("(continuing) ## Part") for c in chunks[1:])
