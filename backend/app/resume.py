"""Resume text extraction and DOCX export."""
import io
import re

from docx import Document
from pypdf import PdfReader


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
