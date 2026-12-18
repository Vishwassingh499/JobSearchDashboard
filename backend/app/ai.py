"""AI resume analysis and per-job tailoring (Claude or any OpenAI-compatible provider), with heuristic fallbacks."""
import json
import os
import re
import time
from pathlib import Path

import httpx

from . import db, matching
from .sources import ssl_context

ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")

# Everything except Anthropic is spoken to through the OpenAI-style /chat/completions API.
PROVIDERS = {
    "gemini": {
        "label": "Google Gemini (free tier)", "needs_key": True, "key_url": "https://aistudio.google.com/apikey",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "note": "Free keys have rate limits. Google may use free-tier prompts to improve its products, so your resume text would be shared.",
    },
    "openrouter": {
        "label": "OpenRouter (free models)", "needs_key": True, "key_url": "https://openrouter.ai/keys",
        "base_url": "https://openrouter.ai/api/v1",
        "note": "Only models priced at $0 are listed. Free models are rate limited and some providers log prompts.",
    },
    "ollama": {
        "label": "Ollama (runs on this computer, free and private)", "needs_key": False, "key_url": "https://ollama.com/download",
        "base_url": "http://localhost:11434/v1",
        "note": "Install Ollama, run `ollama pull <model>`, and keep it running. Nothing leaves your machine. Small local models write weaker resumes.",
    },
    "custom": {
        "label": "Other OpenAI-compatible API", "needs_key": True, "key_url": "", "base_url": "",
        "note": "Any service that offers /chat/completions (Groq, Together, LM Studio, ...). Enter its base URL.",
    },
    "anthropic": {
        "label": "Anthropic Claude (paid)", "needs_key": True, "key_url": "https://console.anthropic.com", "base_url": "",
        "note": "Best quality for resume tailoring. Billed per use.",
    },
}

# Free tiers cap request sizes, so keep prompts compact.
MAX_RESUME_CHARS = 10000
MAX_JOB_CHARS = 6000


class AIError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def _path() -> Path:
    return db.DB_PATH.parent / "ai.json"


def get_config() -> dict | None:
    """ANTHROPIC_API_KEY in the environment wins; otherwise use what was saved from the dashboard."""
    key = os.getenv("ANTHROPIC_API_KEY")
    if key:
        return {"provider": "anthropic", "api_key": key, "model": ANTHROPIC_MODEL, "base_url": ""}
    try:
        cfg = json.loads(_path().read_text())
        return cfg if cfg.get("provider") in PROVIDERS and cfg.get("model") else None
    except (OSError, ValueError):
        return None


def available() -> bool:
    return get_config() is not None


def describe() -> dict:
    cfg = get_config()
    return {"ai_provider": cfg["provider"] if cfg else None, "ai_model": cfg["model"] if cfg else None}


def _json_from(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0) if m else text)
    except ValueError:
        raise AIError("The model did not return valid JSON. Try a stronger model.")


def _error_from(resp: httpx.Response) -> AIError:
    detail = ""
    try:
        body = resp.json()
        body = body[0] if isinstance(body, list) and body else body
        err = body.get("error", body) if isinstance(body, dict) else body
        detail = err.get("message", "") if isinstance(err, dict) else str(err)
    except ValueError:
        detail = resp.text
    code = resp.status_code
    if code in (401, 403) or (code == 400 and "api key" in detail.lower()):
        return AIError("The provider rejected the API key. Check that it is correct and enabled.")
    if code == 404:
        hint = " Turn on “Free model publication” at openrouter.ai/settings/privacy, or pick a model without a data-policy restriction." if "data policy" in detail.lower() else ""
        return AIError(f"The provider says this model or endpoint doesn't exist for your key: “{detail[:160] or 'not found'}”. Use 'Load models' and pick one from the list, and check the base URL.{hint}", 404)
    if code == 429:
        return AIError("Rate limit or quota reached on this provider. Wait a bit or switch model/provider.")
    return AIError(f"Provider error {code}: {detail[:200]}")


def _request(method: str, url: str, cfg: dict, **kwargs) -> httpx.Response:
    headers = {"Content-Type": "application/json"}
    if cfg.get("api_key"):
        headers["Authorization"] = f"Bearer {cfg['api_key']}"
    try:
        resp = httpx.request(method, url, headers=headers, timeout=cfg.get("timeout", 180), verify=ssl_context(), **kwargs)
    except httpx.ConnectError:
        raise AIError(f"Could not connect to {url.split('/chat')[0].split('/models')[0]}. Is the service running and reachable from this network?")
    except httpx.TimeoutException:
        raise AIError(f"The AI provider didn't answer within {int(cfg.get('timeout', 180))} seconds. Check your network or proxy, or try another provider or model.")
    except httpx.HTTPError as e:
        raise AIError(f"Network error talking to the AI provider: {type(e).__name__}")
    if resp.status_code >= 400:
        raise _error_from(resp)
    return resp


def _chat(cfg: dict, system: str, user: str, max_tokens: int) -> str:
    if cfg["provider"] == "anthropic":
        import anthropic
        client = anthropic.Anthropic(api_key=cfg["api_key"], http_client=httpx.Client(verify=ssl_context(), timeout=cfg.get("timeout", 120)))
        try:
            msg = client.messages.create(model=cfg["model"], max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": user}])
        except anthropic.AuthenticationError:
            raise AIError("Anthropic rejected the API key.")
        except anthropic.RateLimitError:
            raise AIError("Anthropic rate limit reached. Try again shortly.")
        except anthropic.APIError as e:
            raise AIError(f"Anthropic error: {str(e)[:200]}")
        return "".join(b.text for b in msg.content if b.type == "text")
    payload = {
        "model": cfg["model"], "max_tokens": max_tokens, "temperature": 0.2,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    resp = _request("POST", f"{cfg['base_url'].rstrip('/')}/chat/completions", cfg, json=payload)
    try:
        return resp.json()["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError, ValueError):
        raise AIError("Unexpected response from the AI provider.")


def _ask(system: str, user: str, max_tokens: int = 4000) -> dict:
    return _json_from(_chat(get_config(), system, user, max_tokens))


_NON_TEXT = re.compile(r"embed|imagen|image|tts|veo|lyria|audio|live|robotics|aqa|transcribe", re.I)


def list_models(provider: str, api_key: str, base_url: str) -> dict:
    spec = PROVIDERS.get(provider)
    if not spec or provider == "anthropic":
        return {"models": [], "suggested": ANTHROPIC_MODEL if provider == "anthropic" else ""}
    cfg = {"provider": provider, "api_key": api_key.strip(), "base_url": (base_url or spec["base_url"]).strip(), "timeout": 25}
    if not cfg["base_url"]:
        raise AIError("Enter the API base URL first.")
    data = _request("GET", f"{cfg['base_url'].rstrip('/')}/models", cfg).json()
    items = data.get("data", data) if isinstance(data, dict) else data
    models = []
    for m in items if isinstance(items, list) else []:
        mid = (m.get("id") or m.get("name") or "") if isinstance(m, dict) else str(m)
        mid = mid.removeprefix("models/")
        if not mid:
            continue
        if provider == "openrouter":
            pricing = m.get("pricing") or {}
            out_mods = (m.get("architecture") or {}).get("output_modalities") or ["text"]
            if str(pricing.get("prompt")) != "0" or str(pricing.get("completion")) != "0" or out_mods != ["text"] or _NON_TEXT.search(mid):
                continue
        elif provider == "gemini" and _NON_TEXT.search(mid):
            continue
        models.append(mid)
    models.sort()
    return {"models": models, "suggested": (ranked(provider, models) or [""])[0]}


_UNSTABLE = re.compile(r"preview|exp|thinking|tuning|learnlm|vision|computer|customtools|deep-research|nano|banana", re.I)


def ranked(provider: str, models: list[str]) -> list[str]:
    """Best-first: for Gemini the newest stable Flash model (older ones get retired and 404), otherwise the usual small instruction models."""
    if provider == "gemini":
        def key(m: str):
            v = re.search(r"gemini-(\d+(?:\.\d+)?)-flash(-lite)?$", m)
            return (0, -float(v.group(1)), 1 if v.group(2) else 0) if v else (1, 0, 0)
        stable = [m for m in models if not _UNSTABLE.search(m)]
        return sorted(stable, key=key) + [m for m in models if m not in stable]
    if provider == "openrouter":
        order = ("llama-3.3-70b", "gpt-oss", "qwen", "gemma", "llama", "mistral")
        return sorted(models, key=lambda m: next((i for i, k in enumerate(order) if k in m.lower()), len(order)))
    preferred = [m for m in models if any(k in m for k in ("flash", "gemma", "llama", "qwen"))]
    return preferred + [m for m in models if m not in preferred]


def connect(provider: str, api_key: str, model: str, base_url: str) -> None:
    """Verifies the provider answers with these settings, then saves them (file readable only by you)."""
    spec = PROVIDERS.get(provider)
    if not spec:
        raise ValueError("Unknown provider")
    cfg = {"provider": provider, "api_key": api_key.strip(), "model": model.strip() or (ANTHROPIC_MODEL if provider == "anthropic" else ""), "base_url": (base_url or spec["base_url"]).strip()}
    if spec["needs_key"] and not cfg["api_key"]:
        raise ValueError("An API key is required for this provider.")
    if provider != "anthropic" and not cfg["base_url"]:
        raise ValueError("Enter the API base URL.")
    if not cfg["model"]:
        raise ValueError("Choose a model (click 'Load models').")
    probe = {**cfg, "timeout": 35}  # a connection test must fail fast; real work later gets the long timeout
    deadline = time.monotonic() + 60
    try:
        _chat(probe, "Reply with the word ok.", "ping", 200)  # raises AIError if it doesn't work
    except AIError as first:
        # A 404 usually means that particular model isn't available to this key (retired, not enabled, not pulled). Try the provider's best alternatives.
        if first.status != 404 or provider not in ("gemini", "openrouter", "custom"):
            raise
        alternatives = [m for m in ranked(provider, list_models(provider, cfg["api_key"], cfg["base_url"])["models"]) if m != cfg["model"]][:5]
        for m in alternatives:
            if time.monotonic() > deadline:
                break
            try:
                _chat({**probe, "model": m}, "Reply with the word ok.", "ping", 200)
            except AIError:
                continue
            cfg["model"] = m
            break
        else:
            raise first
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(cfg, f)


def disconnect() -> None:
    _path().unlink(missing_ok=True)


ANALYZE_SYSTEM = """You are a technical recruiter reviewing an entry-level software developer resume.
Return ONLY JSON: {"score": 0-100, "skills": [str], "strengths": [str], "issues": [str],
"suggestions": [str], "target_roles": [str]}. Be specific and actionable."""

TAILOR_SYSTEM = """You tailor an entry-level software developer's resume to one job posting.
STRICT RULES: never invent employers, titles, dates, degrees, skills or metrics the candidate did not state.
You may reorder, re-emphasise, reword, and mirror the job's terminology only where the candidate's real experience supports it.
Keep the resume plain text/markdown (use '# Name', '## Section', '- bullet'), ideally one page.
Return ONLY JSON: {"tailored_resume": str, "changes": [{"section": str, "change": str, "reason": str}],
"suggestions": [str] (things the candidate could genuinely add/learn to fit better, not applied automatically),
"match_score": 0-100, "missing_skills": [str], "cover_note": str (max 120 words, honest, specific)}."""


def analyze_resume(text: str) -> dict:
    base = matching.heuristic_resume_analysis(text)
    if not available():
        return base
    try:
        res = _ask(ANALYZE_SYSTEM, f"RESUME:\n{text[:MAX_RESUME_CHARS]}")
        if not isinstance(res.get("score"), (int, float)):
            raise AIError("The model's answer was missing a score. Try a stronger model.")
        res["ai_used"] = True
        res.setdefault("issues", base["issues"])
        res.setdefault("skills", base["skills"])
        return res
    except Exception as exc:  # fall back rather than blocking the user
        base["ai_error"] = str(exc)
        return base


DOCX_TAILOR_SYSTEM = """You tailor an entry-level software developer's resume to one job posting by rewording individual lines IN PLACE.
The resume's formatting must not change, so:
- You may only rewrite lines that have an id in square brackets. Never add, remove, merge, split or reorder lines. Lines marked [locked] must not be touched.
- Keep each rewritten line about the same length (within 15%) and keep any leading bullet character and every <TAB> token exactly as it appears: <TAB> marks a tab stop in the layout.
- Rewrite only where it helps for this job (at most 12 lines): lead with the most relevant real experience, mirror the posting's terminology where the candidate genuinely did that work,
  tighten weak wording, and reorder items inside a skills line.
STRICT RULES: never invent employers, titles, dates, degrees, skills, tools, numbers or metrics that are not already in the resume.
Return ONLY JSON: {"edits": [{"id": int, "text": str, "reason": str}], "suggestions": [str] (things the candidate could genuinely learn or add; they are not applied automatically),
"match_score": 0-100, "missing_skills": [str], "cover_note": str (max 120 words, honest, specific)}"""

_NUMBER = re.compile(r"\d[\d,.]*[%kKmM+]?")


def vet_edits(units: list[dict], raw: list, resume_text: str) -> tuple[list[dict], int]:
    """Keep only edits that cannot damage the resume: right line, same layout footprint, and no skills or numbers the resume doesn't already have."""
    by_id = {u["id"]: u for u in units}
    known = resume_text + "\n" + "\n".join(u["text"] for u in units)
    known_skills, known_numbers = matching.extract_skills(known), set(_NUMBER.findall(known))
    kept, dropped, seen = [], 0, set()
    for e in raw[:25] if isinstance(raw, list) else []:
        try:
            uid, new = int(e["id"]), str(e["text"]).replace("\r", "").replace("\n", " ").replace("<TAB>", "\t")
        except (KeyError, TypeError, ValueError):
            dropped += 1
            continue
        u = by_id.get(uid)
        if not u or not u["editable"] or uid in seen:
            dropped += 1
            continue
        old = u["text"]
        prefix = re.match(r"^[^\w(]*", old).group(0)  # bullet marker and indent are part of the layout
        if prefix and not new.startswith(prefix):
            new = prefix + re.sub(r"^[^\w(]*", "", new)
        new = new.rstrip() + old[len(old.rstrip()):]
        if new.strip() == old.strip():
            continue
        old_len, new_len = len(old.strip()), len(new.strip())
        if new_len > old_len * 1.15 + 8 or new_len < old_len * 0.6 or old.count("\t") != new.count("\t"):
            dropped += 1  # would reflow the page
            continue
        if matching.extract_skills(new) - known_skills or set(_NUMBER.findall(new)) - known_numbers:
            dropped += 1  # adds a skill or figure that is not on the resume
            continue
        seen.add(uid)
        kept.append({"id": uid, "old": old, "new": new, "reason": str(e.get("reason", "")).strip()[:240], "section": u["section"], "accepted": True})
    return kept, dropped


def tailor_docx(units: list[dict], resume_text: str, job: dict) -> dict:
    """Format-preserving tailoring: proposes line-level rewrites that are applied to the original document."""
    jd = f"{job['title']} at {job['company']} ({job.get('location', '')})\n\n{job.get('description', '')[:MAX_JOB_CHARS]}"
    m = matching.match(resume_text, jd)
    result = {"edits": [], "changes": [], "suggestions": [f"The posting mentions '{s}' - add it only if you have real experience with it." for s in m["missing"][:8]],
              "match_score": m["score"], "missing_skills": m["missing"], "ai_used": False, "dropped_edits": 0,
              "cover_note": f"Hi {job['company']} team, I'm excited to apply for the {job['title']} role. My experience with {', '.join(m['matched'][:4]) or 'software development'} aligns well with your requirements, and I'd love to contribute."}
    if not available():
        result["suggestions"].append("Connect an AI provider (the AI badge, top right) to get suggested rewrites. Your resume's formatting is never changed.")
        return result
    lines = "\n".join((f"[{u['id']}] {u['text']}" if u["editable"] else f"[locked] {u['text']}").replace("\t", "<TAB>") for u in units)
    try:
        res = _ask(DOCX_TAILOR_SYSTEM, f"JOB POSTING:\n{jd}\n\nRESUME LINES:\n{lines[:MAX_RESUME_CHARS * 2]}", 4000)
        edits, dropped = vet_edits(units, res.get("edits"), resume_text)
        for key in ("suggestions", "missing_skills"):
            if isinstance(res.get(key), list) and res[key]:
                result[key] = [str(x) for x in res[key]][:10]
        if isinstance(res.get("match_score"), (int, float)):
            result["match_score"] = int(res["match_score"])
        if isinstance(res.get("cover_note"), str) and res["cover_note"].strip():
            result["cover_note"] = res["cover_note"].strip()
        result.update(edits=edits, dropped_edits=dropped, ai_used=bool(edits))
        if not edits:
            result["ai_error"] = "The model proposed no usable rewrites (they would have changed your layout or added facts that are not on your resume), so your resume is unchanged."
    except Exception as exc:
        result["ai_error"] = str(exc)
    return result


def tailor_resume(resume_text: str, job: dict) -> dict:
    jd = f"{job['title']} at {job['company']} ({job.get('location', '')})\n\n{job.get('description', '')[:MAX_JOB_CHARS]}"
    m = matching.match(resume_text, jd)
    if available():
        try:
            res = _ask(TAILOR_SYSTEM, f"JOB POSTING:\n{jd}\n\nCANDIDATE RESUME:\n{resume_text[:MAX_RESUME_CHARS]}", 4000)
            if not isinstance(res.get("tailored_resume"), str) or len(res["tailored_resume"]) < 100:
                raise AIError("The model did not return a usable resume. Try a stronger model.")
            res.setdefault("changes", [])
            res.setdefault("suggestions", [])
            res.setdefault("missing_skills", m["missing"])
            res.setdefault("match_score", m["score"])
            res.setdefault("cover_note", "")
            res["ai_used"] = True
            return res
        except Exception as exc:
            err = str(exc)
    else:
        err = None
    return _heuristic_tailor(resume_text, job, m, err)


def _heuristic_tailor(resume_text: str, job: dict, m: dict, err: str | None) -> dict:
    """Without an LLM we never rewrite content; we only surface a 'Relevant skills' line and advice."""
    tailored = resume_text
    if m["matched"]:
        tailored = f"{resume_text.rstrip()}\n\n## Skills relevant to this role\n- {', '.join(m['matched'])}\n"
    suggestions = [f"The posting mentions '{s}' - add it only if you have real experience with it." for s in m["missing"][:8]]
    suggestions.append("Connect an AI provider (the AI badge, top right) to enable full tailoring of bullet points and summary.")
    return {
        "tailored_resume": tailored,
        "changes": [{"section": "Skills", "change": "Added a line listing your skills that the posting asks for", "reason": "Helps ATS keyword matching"}] if m["matched"] else [],
        "suggestions": suggestions, "match_score": m["score"], "missing_skills": m["missing"],
        "cover_note": f"Hi {job['company']} team, I'm excited to apply for the {job['title']} role. My experience with {', '.join(m['matched'][:4]) or 'software development'} aligns well with your requirements, and I'd love to contribute.",
        "ai_used": False, **({"ai_error": err} if err else {}),
    }
