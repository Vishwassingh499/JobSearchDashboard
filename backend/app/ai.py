"""Claude-powered resume analysis and per-job tailoring, with heuristic fallbacks."""
import json
import os
import re

from . import matching

MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5")


def available() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def _client():
    import anthropic
    import httpx

    from .sources import ssl_context
    return anthropic.Anthropic(http_client=httpx.Client(verify=ssl_context(), timeout=120))


def _json_from(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)


def _ask(system: str, user: str, max_tokens: int = 4000) -> dict:
    msg = _client().messages.create(model=MODEL, max_tokens=max_tokens, system=system, messages=[{"role": "user", "content": user}])
    return _json_from("".join(b.text for b in msg.content if b.type == "text"))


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
        res = _ask(ANALYZE_SYSTEM, f"RESUME:\n{text[:12000]}")
        res["ai_used"] = True
        res.setdefault("issues", base["issues"])
        return res
    except Exception as exc:  # fall back rather than blocking the user
        base["ai_error"] = str(exc)
        return base


def tailor_resume(resume_text: str, job: dict) -> dict:
    jd = f"{job['title']} at {job['company']} ({job.get('location', '')})\n\n{job.get('description', '')[:8000]}"
    m = matching.match(resume_text, jd)
    if available():
        try:
            res = _ask(TAILOR_SYSTEM, f"JOB POSTING:\n{jd}\n\nCANDIDATE RESUME:\n{resume_text[:12000]}", 6000)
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
    suggestions.append("Set ANTHROPIC_API_KEY to enable full AI tailoring of bullet points and summary.")
    return {
        "tailored_resume": tailored,
        "changes": [{"section": "Skills", "change": "Added a line listing your skills that the posting asks for", "reason": "Helps ATS keyword matching"}] if m["matched"] else [],
        "suggestions": suggestions, "match_score": m["score"], "missing_skills": m["missing"],
        "cover_note": f"Hi {job['company']} team, I'm excited to apply for the {job['title']} role. My experience with {', '.join(m['matched'][:4]) or 'software development'} aligns well with your requirements, and I'd love to contribute.",
        "ai_used": False, **({"ai_error": err} if err else {}),
    }
