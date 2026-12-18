"""Gmail reply tracking over IMAP (use a Gmail App Password, never your real password)."""
import email
import imaplib
import os
import re
from datetime import date, timedelta
from email.header import decode_header, make_header
from email.utils import parseaddr

RANK = {"draft": 0, "applied": 1, "acknowledged": 2, "assessment": 3, "interview": 4, "offer": 5}

RULES = [
    ("rejected", r"unfortunately|not (?:be )?moving forward|will not be (?:moving|proceeding)|other candidates|regret to inform|decided not to (?:proceed|move)|no longer (?:being )?consider"),
    ("offer", r"pleased to offer|offer letter|we(?:'d| would) like to offer|extend (?:you )?an offer"),
    ("interview", r"interview|schedule a (?:call|chat)|next round|speak with you|meet with (?:our|the) team"),
    ("assessment", r"assessment|coding (?:challenge|test)|hackerrank|codility|codesignal|take[- ]home|online test"),
    ("acknowledged", r"thank(?:s| you) for (?:applying|your application|your interest)|received your application|application (?:has been )?received|we(?:'ve| have) received"),
]


def configured() -> bool:
    return bool(os.getenv("GMAIL_USER") and os.getenv("GMAIL_APP_PASSWORD"))


def classify(subject: str, body: str) -> str | None:
    text = f"{subject}\n{body[:3000]}".lower()
    for status, pattern in RULES:
        if re.search(pattern, text):
            return status
    return None


def _norm(name: str) -> str:
    name = re.sub(r"\b(pvt|private|limited|ltd|inc|llc|technologies|software)\b", " ", name.lower())
    return re.sub(r"[^a-z0-9]", "", name)


def matches_company(company: str, sender: str, subject: str, body: str) -> bool:
    key = _norm(company)
    if len(key) < 3:
        return False
    haystack = _norm(sender) + "|" + _norm(subject) + "|" + _norm(body[:2000])
    return key in haystack


def next_status(current: str, detected: str) -> str:
    if detected == "rejected":
        return current if current == "offer" else "rejected"
    if current in ("rejected", "withdrawn"):
        return current
    return detected if RANK.get(detected, 0) > RANK.get(current, 0) else current


def _body(msg) -> str:
    parts = msg.walk() if msg.is_multipart() else [msg]
    for part in parts:
        if part.get_content_type() == "text/plain":
            payload = part.get_payload(decode=True) or b""
            return payload.decode(part.get_content_charset() or "utf-8", errors="ignore")
    return ""


def fetch_recent(days: int = 30, limit: int = 200) -> list[dict]:
    since = (date.today() - timedelta(days=days)).strftime("%d-%b-%Y")
    imap = imaplib.IMAP4_SSL(os.getenv("IMAP_HOST", "imap.gmail.com"))
    try:
        imap.login(os.environ["GMAIL_USER"], os.environ["GMAIL_APP_PASSWORD"])
        imap.select("INBOX", readonly=True)
        _, data = imap.search(None, "SINCE", since)
        ids = data[0].split()[-limit:]
        out = []
        for i in ids:
            _, parts = imap.fetch(i, "(RFC822)")
            msg = email.message_from_bytes(parts[0][1])
            out.append({
                "message_id": msg.get("Message-ID", f"imap-{i.decode()}"),
                "sender": f"{parseaddr(msg.get('From', ''))[0]} {parseaddr(msg.get('From', ''))[1]}",
                "subject": str(make_header(decode_header(msg.get("Subject", "")))),
                "body": _body(msg),
            })
        return out
    finally:
        try:
            imap.logout()
        except Exception:
            pass
