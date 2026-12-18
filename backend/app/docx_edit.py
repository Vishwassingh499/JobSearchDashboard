"""Format-preserving resume editing.

The resume is kept as a Word document (the original DOCX, or a PDF converted to DOCX). Edits replace the text of individual lines
in place, touching only the characters that changed, so fonts, sizes, bold/italic, colours, bullets, tabs, tables, columns and
spacing stay exactly as they were.
"""
import io
import re
from copy import deepcopy

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_CONTACT = re.compile(r"@|https?://|www\.|linkedin\.com|github\.com|\+?\d[\d\s().-]{8,}\d")


def _in_fallback(el) -> bool:
    node = el.getparent()
    while node is not None:
        if node.tag.endswith("}Fallback"):  # mc:AlternateContent repeats text boxes in a fallback copy
            return True
        node = node.getparent()
    return False


def _explode_runs(p) -> None:
    """Make every run hold exactly one content element (text, tab or break) so lines and tabs can be addressed."""
    for r in list(p.iter(qn("w:r"))):
        kids = [c for c in r if c.tag != qn("w:rPr")]
        if len(kids) < 2:
            continue
        rpr = r.find(qn("w:rPr"))
        anchor = r
        for kid in kids[1:]:
            new = OxmlElement("w:r")
            if rpr is not None:
                new.append(deepcopy(rpr))
            new.append(kid)
            anchor.addnext(new)
            anchor = new


def _is_bold(run) -> bool:
    rpr = run.find(qn("w:rPr"))
    b = rpr.find(qn("w:b")) if rpr is not None else None
    return b is not None and b.get(qn("w:val"), "true") not in ("0", "false")


def load(data: bytes):
    return Document(io.BytesIO(data))


def units(doc) -> list[dict]:
    """Every non-empty line of text in document order, with the pieces needed to edit it in place.

    Deterministic: the same document always yields the same ids, so edits stored by id can be re-applied later."""
    out, section = [], ""
    for p in doc.element.body.iter(qn("w:p")):
        if _in_fallback(p):
            continue
        _explode_runs(p)
        lines, cur = [], []
        for r in p.iter(qn("w:r")):
            child = next((c for c in r if c.tag != qn("w:rPr")), None)
            if child is None:
                continue
            if child.tag == qn("w:br") and child.get(qn("w:type")) in (None, "textWrapping"):
                lines.append(cur)
                cur = []
            elif child.tag == qn("w:t"):
                cur.append({"kind": "t", "el": child, "run": r})
            elif child.tag == qn("w:tab"):
                cur.append({"kind": "tab", "el": child, "run": r})
        lines.append(cur)
        for pieces in lines:
            text = "".join((pc["el"].text or "") if pc["kind"] == "t" else "\t" for pc in pieces)
            if not text.strip():
                continue
            bold = all(_is_bold(pc["run"]) for pc in pieces if pc["kind"] == "t" and (pc["el"].text or "").strip())
            stripped = text.strip()
            heading = len(stripped) <= 40 and not re.search(r"[.;]$", stripped) and (stripped.isupper() or (bold and len(stripped.split()) <= 4))
            if heading:
                section = stripped.title() if stripped.isupper() else stripped
            protected = heading or bool(_CONTACT.search(text)) or not out  # headings, contact lines and the name line
            out.append({"id": len(out), "text": text, "pieces": pieces, "editable": not protected, "heading": heading, "section": section})
    return out


def _set_text(t_el, text: str) -> None:
    t_el.text = text
    t_el.set(_XML_SPACE, "preserve")


def apply_line_edit(unit: dict, new_text: str) -> bool:
    """Replace a line's text, rewriting only the changed span and keeping the formatting of every run. False if it can't be done safely."""
    old = unit["text"]
    if new_text == old:
        return True
    if old.count("\t") != new_text.count("\t") or "\n" in new_text:
        return False
    limit = min(len(old), len(new_text))
    p = 0
    while p < limit and old[p] == new_text[p]:
        p += 1
    s = 0
    while s < limit - p and old[len(old) - 1 - s] == new_text[len(new_text) - 1 - s]:
        s += 1
    old_end, new_mid = len(old) - s, new_text[p:len(new_text) - s]

    spans, pos = [], 0  # (piece, start, end) for text pieces; tabs advance the position but can't be edited
    for pc in unit["pieces"]:
        n = len(pc["el"].text or "") if pc["kind"] == "t" else 1
        if pc["kind"] == "t":
            spans.append((pc, pos, pos + n))
        elif p < pos + n and old_end > pos:
            return False  # the change would overwrite a tab
        pos += n

    hit = [sp for sp in spans if sp[1] < old_end and sp[2] > p]
    if not hit:  # pure insertion: put it at the end of the piece before the insertion point (or start of the next)
        before = [sp for sp in spans if sp[2] >= p and sp[1] <= p]
        if not before:
            return False
        pc, start, _ = before[0]
        t = pc["el"].text or ""
        _set_text(pc["el"], t[:p - start] + new_mid + t[p - start:])
        return True
    for idx, (pc, start, end) in enumerate(hit):
        t = pc["el"].text or ""
        keep_left, keep_right = max(p - start, 0), max(end - old_end, 0)
        left, right = t[:keep_left], t[len(t) - keep_right:] if keep_right else ""
        _set_text(pc["el"], left + (new_mid if idx == 0 else "") + right)
    return True


def apply_edits(data: bytes, edits: list[dict]) -> bytes:
    """Apply accepted edits ({"id", "new", "accepted"}) to the document and return the new DOCX bytes."""
    doc = load(data)
    by_id = {u["id"]: u for u in units(doc)}
    for e in edits:
        u = by_id.get(e["id"])
        if u and e.get("accepted", True) and e.get("new"):
            apply_line_edit(u, e["new"])
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
