"""Resume text extraction, and turning an uploaded file into an editable Word document that keeps its formatting."""
import io
import logging
import re
import tempfile
from pathlib import Path

from docx import Document
from pypdf import PdfReader


def pdf_to_docx(data: bytes) -> bytes | None:
    """Convert a text-based PDF to Word, keeping fonts, sizes, bold/italic, colours, tabs and tables. None if conversion isn't possible."""
    try:
        from pdf2docx import Converter
    except ImportError:
        return None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp, "in.pdf"), Path(tmp, "out.docx")
            src.write_bytes(data)
            logging.disable(logging.INFO)  # pdf2docx is chatty
            try:
                cv = Converter(str(src))
                cv.convert(str(dst))
                cv.close()
            finally:
                logging.disable(logging.NOTSET)
            return dst.read_bytes() if dst.exists() else None
    except Exception:
        return None


def prepare_base(filename: str, data: bytes) -> tuple[bytes | None, str, str]:
    """(editable Word document or None, format kind, note for the user). Edits are applied to this document so the layout never changes."""
    name = filename.lower()
    if name.endswith(".docx"):
        return data, "docx", "Your Word file's formatting is kept exactly; tailoring edits only the wording of individual lines."
    if name.endswith(".pdf"):
        converted = pdf_to_docx(data)
        if converted:
            return converted, "pdf", ("Your PDF was converted to Word so it can be edited with its fonts, bold text and layout kept. "
                                      "Conversion is close but not always pixel-perfect; for an exact match upload your original Word (.docx) file.")
        return None, "text", "This PDF could not be converted to Word, so formatting can't be preserved. Upload your Word (.docx) file for exact formatting."
    return None, "text", "Plain-text resumes have no formatting to keep. Upload your Word (.docx) or PDF file to keep your layout."


def extract_text(filename: str, data: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)
    elif name.endswith(".docx"):
        doc = Document(io.BytesIO(data))
        text = "\n".join(p.text for p in doc.paragraphs)
        for table in doc.tables:
            for row in table.rows:
                text += "\n" + " | ".join(c.text for c in row.cells)
    elif name.endswith((".txt", ".md")):
        text = data.decode("utf-8", errors="ignore")
    else:
        raise ValueError("Unsupported file type. Upload PDF, DOCX, TXT or MD.")
    text = text.strip()
    if len(text) < 50:
        raise ValueError("Could not read any text from this file (scanned PDF?). Try a DOCX or text-based PDF.")
    return text


def to_docx(markdownish: str) -> bytes:
    doc = Document()
    for line in markdownish.splitlines():
        line = line.rstrip()
        if not line:
            continue
        if m := re.match(r"^(#{1,3})\s+(.*)", line):
            doc.add_heading(m.group(2), level=min(len(m.group(1)), 3))
        elif re.match(r"^\s*[-*•]\s+", line):
            doc.add_paragraph(re.sub(r"^\s*[-*•]\s+", "", line), style="List Bullet")
        else:
            doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
