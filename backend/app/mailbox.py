"""Gmail reply tracking over IMAP (use a Gmail App Password, never your real password)."""
import email
import imaplib
import json
import os
import re
import ssl
from datetime import date, timedelta
from email.header import decode_header, make_header
from email.utils import parseaddr
from pathlib import Path

from . import db

RANK = {"draft": 0, "applied": 1, "acknowledged": 2, "assessment": 3, "interview": 4, "offer": 5}

RULES = [
    ("rejected", r"unfortunately|not (?:be )?moving forward|will not be (?:moving|proceeding)|other candidates|regret to inform|decided not to (?:proceed|move)|no longer (?:being )?consider"),
    ("offer", r"pleased to offer|offer letter|we(?:'d| would) like to offer|extend (?:you )?an offer"),
    ("interview", r"interview|schedule a (?:call|chat)|next round|speak with you|meet with (?:our|the) team"),
    ("assessment", r"assessment|coding (?:challenge|test)|hackerrank|codility|codesignal|take[- ]home|online test"),
    ("acknowledged", r"thank(?:s| you) for (?:applying|your application|your interest)|received your application|application (?:has been )?received|we(?:'ve| have) received"),
]


def _cred_path() -> Path:
    return db.DB_PATH.parent / "gmail.json"


def get_credentials() -> tuple[str, str] | None:
    """Environment variables win; otherwise use what was saved from the dashboard."""
    user, pw = os.getenv("GMAIL_USER"), os.getenv("GMAIL_APP_PASSWORD")
    if user and pw:
        return user, pw
    try:
        data = json.loads(_cred_path().read_text())
        return data["user"], data["password"]
    except (OSError, ValueError, KeyError):
        return None


def configured() -> bool:
    return get_credentials() is not None


def connected_user() -> str | None:
    creds = get_credentials()
    return creds[0] if creds else None


def _imap(user: str, password: str) -> imaplib.IMAP4_SSL:
    try:
        import truststore
        ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    except Exception:
        ctx = ssl.create_default_context()
    imap = imaplib.IMAP4_SSL(os.getenv("IMAP_HOST", "imap.gmail.com"), ssl_context=ctx, timeout=20)
    try:
        imap.login(user, password)
    except Exception:
        try:
            imap.logout()
        except Exception:
            pass
        raise
    return imap


def connect(user: str, password: str) -> None:
    """Verifies the login works, then saves it (file readable only by you). Raises on failure."""
    password = re.sub(r"\s+", "", password)  # Google displays app passwords in groups of four
    try:
        _imap(user, password).logout()
    except imaplib.IMAP4.error:
        raise ValueError("Gmail rejected this login. Use a 16-character App Password (not your normal password) and make sure IMAP is enabled in Gmail settings.")
    except OSError as e:
        raise ConnectionError(
            f"Could not reach Gmail ({type(e).__name__}). Your network or a corporate proxy may be blocking "
            "IMAP (imap.gmail.com:993). Try a different network, or update statuses manually in the meantime."
        )
    path = _cred_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump({"user": user, "password": password}, f)


def disconnect() -> None:
    _cred_path().unlink(missing_ok=True)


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
    imap = _imap(*get_credentials())
    try:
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
