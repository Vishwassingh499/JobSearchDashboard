"""API keys for optional job-search services, saved on this computer only (file readable just by you)."""
import json
import os

from . import db


def _path():
    return db.DB_PATH.parent / "jobapis.json"


def _load() -> dict:
    try:
        return json.loads(_path().read_text())
    except (OSError, ValueError):
        return {}


def _store(data: dict) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)


def adzuna() -> dict | None:
    d = _load().get("adzuna")
    return d if d and d.get("app_id") and d.get("app_key") else None


def save_adzuna(app_id: str, app_key: str, country: str) -> None:
    data = _load()
    data["adzuna"] = {"app_id": app_id.strip(), "app_key": app_key.strip(), "country": country}
    _store(data)


def clear_adzuna() -> None:
    data = _load()
    data.pop("adzuna", None)
    _store(data)


# Services that need a single API key: SerpApi (Google Jobs) and JSearch (LinkedIn, Indeed, Glassdoor, ... via Google for Jobs).
KEYED = ("serpapi", "jsearch")


def keyed(name: str) -> str | None:
    d = _load().get(name)
    return d.get("api_key") if isinstance(d, dict) and d.get("api_key") else None


def save_keyed(name: str, api_key: str) -> None:
    data = _load()
    data[name] = {"api_key": api_key.strip()}
    _store(data)


def clear_keyed(name: str) -> None:
    data = _load()
    data.pop(name, None)
    _store(data)
