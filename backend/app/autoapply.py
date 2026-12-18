"""Assisted job applications in a real Chrome window.

The app opens the company's application form, fills it from the user's saved profile, attaches the tailored resume and, only if the user
allowed it and nothing is left over, presses Submit. Everything else is handed to the user in the same window; the app then watches for the
company's confirmation page and records the application as submitted.

Hard rules, enforced in code and covered by tests:
* Never tick consent, agreement or terms checkboxes.
* Never invent answers: a question is only answered from the user's saved profile or saved answers; anything else is left for the user.
* Never try to get past a captcha, a verification code or an anti-bot check: the window is handed to the user instead.
"""
import asyncio
import os
import re
import shutil
import time
from pathlib import Path

PROFILE_DEFAULTS = {
    "first_name": "", "last_name": "", "email": "", "phone": "", "country": "India", "location": "", "linkedin": "", "github": "", "portfolio": "",
    "current_company": "", "notice_period": "", "expected_ctc": "", "current_ctc": "", "how_heard": "Job board",
    "work_authorized": "", "needs_sponsorship": "", "willing_relocate": "", "previously_employed": "",
    "eeo_decline": False, "fill_cover_note": True, "answers": [],
}
REQUIRED_PROFILE = ("first_name", "last_name", "email", "phone")
SUPPORTED = ("greenhouse", "lever", "ashby")

HEADLESS = os.getenv("JOBDASH_HEADLESS") == "1"
CHANNEL = os.getenv("JOBDASH_CHROME_CHANNEL", "chrome")
WATCH_SECONDS = int(os.getenv("JOBDASH_WATCH_SECONDS", "1200"))

CONFIRMED = re.compile(
    r"thank you for (applying|your application|your interest|submitting)|thanks for applying|application (has been |was |is )?(successfully )?(submitted|received|sent)|"
    r"we('ve| have) received your application|your application (has been )?(submitted|received)|successfully (submitted|applied)", re.I)
DECLINE = re.compile(r"decline|prefer not|do not wish|don'?t wish|not to (say|answer|disclose|identify)|rather not|choose not", re.I)
_EEO = re.compile(r"gender|race|ethnic|hispanic|latino|veteran|disabilit|sexual orientation|transgender|pronoun", re.I)

# label pattern -> profile key; the first match wins, so specific patterns come first.
_RULES = [
    (re.compile(r"preferred (first )?name|chosen name|nick ?name|first name|given name|forename", re.I), "first_name"),
    (re.compile(r"last name|family name|surname", re.I), "last_name"),
    (re.compile(r"full name|legal name|^name\b|your name", re.I), "full_name"),
    (re.compile(r"e-?mail", re.I), "email"),
    (re.compile(r"phone|mobile|telephone|contact number", re.I), "phone"),
    (re.compile(r"linkedin", re.I), "linkedin"),
    (re.compile(r"github", re.I), "github"),
    (re.compile(r"portfolio|personal (web)?site|website|other website|blog", re.I), "portfolio"),
    (re.compile(r"current (company|employer|organi[sz]ation)|^org\b|present employer", re.I), "current_company"),
    (re.compile(r"notice period", re.I), "notice_period"),
    (re.compile(r"expected (ctc|salary|compensation|pay)|salary expectation|desired (salary|compensation)", re.I), "expected_ctc"),
    (re.compile(r"current (ctc|salary|compensation)", re.I), "current_ctc"),
    (re.compile(r"how did you (hear|learn|find)|where did you (hear|find)|referral source", re.I), "how_heard"),
    (re.compile(r"authori[sz]ed to work|legally (eligible|authori[sz]ed|allowed)|right to work|eligible to work|work authori[sz]ation", re.I), "work_authorized"),
    (re.compile(r"sponsorship|visa", re.I), "needs_sponsorship"),
    (re.compile(r"relocat", re.I), "willing_relocate"),
    (re.compile(r"(previously|ever|currently|formerly).{0,40}(worked|employed|employee).{0,40}|former employee|current employee", re.I), "previously_employed"),
    (re.compile(r"^country|country of residence|country\b.*reside", re.I), "country"),
    (re.compile(r"(current )?(location|city)|where are you (currently )?(based|located)|city of residence", re.I), "location"),
]
_YESNO_KEYS = {"work_authorized", "needs_sponsorship", "willing_relocate", "previously_employed"}


def missing_profile(profile: dict) -> list[str]:
    return [k for k in REQUIRED_PROFILE if not str(profile.get(k, "")).strip()]


def answer_for(label: str, profile: dict) -> tuple[str | None, str]:
    """(value, kind) for a form question, using only what the user saved. kind: text | yesno | decline | none."""
    low = label.lower()
    for a in profile.get("answers") or []:
        if a.get("match") and a.get("answer") and a["match"].strip().lower() in low:
            return str(a["answer"]).strip(), "text"
    if _EEO.search(label):
        return ("__decline__", "decline") if profile.get("eeo_decline") else (None, "none")
    for pattern, key in _RULES:
        if pattern.search(label):
            if key == "full_name":
                value = f"{profile.get('first_name', '')} {profile.get('last_name', '')}".strip()
            else:
                value = str(profile.get(key, "")).strip()
            if not value:
                return None, "none"
            if key in _YESNO_KEYS:
                return ("Yes" if value.lower().startswith("y") else "No"), "yesno"
            return value, "text"
    return None, "none"


def pick_option(options: list[str], want: str, kind: str) -> int | None:
    """Index of the option that best matches the wanted answer, or None."""
    texts = [o.strip().lower() for o in options]
    if kind == "decline":
        return next((i for i, t in enumerate(texts) if DECLINE.search(t)), None)
    w = want.strip().lower()
    for i, t in enumerate(texts):
        if t == w:
            return i
    if kind == "yesno":
        return next((i for i, t in enumerate(texts) if re.match(rf"{re.escape(w)}\b", t)), None)
    for i, t in enumerate(texts):
        if t and (w in t or t in w):
            return i
    return None


# ---- the page ----------------------------------------------------------------------------------------------------
COLLECT_JS = r"""
() => {
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const shown = (e) => !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length);
  const helper = (e) => { const s = getComputedStyle(e); return s.opacity === '0' || s.visibility === 'hidden' || (e.tabIndex === -1 && !e.id && !e.name); };
  const labelFor = (el) => {
    let t = '';
    if (el.id) { const l = document.querySelector('label[for="' + CSS.escape(el.id) + '"]'); if (l) t = l.innerText; }
    if (!t) { const p = el.closest('label'); if (p) t = p.innerText; }
    if (!t && el.getAttribute('aria-labelledby')) t = el.getAttribute('aria-labelledby').split(' ').map((i) => (document.getElementById(i) || {}).innerText || '').join(' ');
    if (!t) t = el.getAttribute('aria-label') || '';
    if (!t) { let box = el.parentElement; for (let i = 0; i < 5 && box && !t; i++, box = box.parentElement) { const f = box.querySelector('label, legend, [class*="label"], h3, h4, [class*="text"]'); if (f && !f.contains(el) && clean(f.innerText)) t = f.innerText; if (box.tagName === 'FORM') break; } }
    if (!t) t = el.getAttribute('placeholder') || '';
    return clean(t).slice(0, 200);
  };
  const star = (label) => /[*\u2731]\s*$/.test(label) || /\u2731/.test(label);
  const flagged = (el) => { const box = (el.parentElement || el).closest('fieldset, [class*="fieldEntry"], [class*="question"], li'); return !!(box && box.querySelector('label[class*="required"], legend[class*="required"], [class*="required-"]')); };
  const inYesNo = (el) => !!el.parentElement && [...el.parentElement.children].some((c) => c.tagName === 'BUTTON' && /^(yes|no)$/i.test(clean(c.innerText)));
  const out = []; const groups = {}; let n = 0;
  const tag = (el) => { const h = String(n++); el.setAttribute('data-jd', h); return h; };
  document.querySelectorAll('input, textarea, select').forEach((el) => {
    const type = (el.type || '').toLowerCase();
    if (['hidden', 'submit', 'button', 'image', 'reset'].includes(type)) return;
    const isChoice = type === 'radio' || type === 'checkbox';
    if (type !== 'file' && !isChoice && (!shown(el) || helper(el))) return;
    const label = labelFor(el);
    if (type === 'checkbox' && inYesNo(el)) return;
    const required = el.required || el.getAttribute('aria-required') === 'true' || star(label) || flagged(el);
    if (type === 'radio') {
      const key = el.name || label; const g = (groups[key] = groups[key] || { kind: 'radio', label: '', required: false, options: [], value: '' });
      const own = clean((el.closest('label') || {}).innerText || label);
      g.options.push({ text: own, handle: tag(el) }); g.required = g.required || required; if (el.checked) g.value = own;
      if (!g.label) { const fs = el.closest('fieldset, [role=radiogroup], [role=group]'); const lg = fs && fs.querySelector('legend, label, [class*="label"]'); g.label = clean(lg ? lg.innerText : ''); }
      return;
    }
    if (type === 'checkbox') { out.push({ kind: 'checkbox', label, required, value: el.checked ? 'on' : '', handle: tag(el) }); return; }
    if (type === 'file') { out.push({ kind: 'file', label: label + ' ' + el.id + ' ' + el.name, required, value: el.files && el.files.length ? 'file' : '', handle: tag(el) }); return; }
    if (el.tagName === 'SELECT') { out.push({ kind: 'select', label, required, options: [...el.options].map((o) => clean(o.text)), value: el.selectedIndex > 0 ? clean(el.options[el.selectedIndex].text) : '', handle: tag(el) }); return; }
    const combo = el.getAttribute('role') === 'combobox' || el.getAttribute('aria-autocomplete');
    if (combo) { const box = el.closest('[class*="select"], [class*="combobox"], div'); const sv = box && box.querySelector('[class*="single-value"], [class*="singleValue"]'); out.push({ kind: 'combobox', label, required, value: sv ? clean(sv.innerText) : (el.value || ''), handle: tag(el) }); return; }
    out.push({ kind: el.tagName === 'TEXTAREA' ? 'textarea' : 'text', label, required, value: el.value || '', handle: tag(el) });
  });
  Object.values(groups).forEach((g) => out.push(g));
  document.querySelectorAll('div, fieldset, section, li').forEach((box) => {
    const btns = [...box.children].filter((c) => c.tagName === 'BUTTON' && /^(yes|no)$/i.test(clean(c.innerText)));
    if (btns.length !== 2 || box.querySelector('input:not([type=hidden]):not([type=checkbox]), select, textarea')) return;
    let label = ''; let up = box;
    for (let i = 0; i < 4 && up && !label; i++, up = up.parentElement) { const f = up.querySelector('label, legend, [class*="label"], [class*="title"]'); if (f && !f.contains(btns[0])) label = clean(f.innerText); }
    const pressed = btns.find((b) => b.getAttribute('aria-pressed') === 'true' || /active|selected/.test(b.className));
    out.push({ kind: 'yesno', label, required: star(label) || flagged(btns[0]), options: btns.map((b) => ({ text: clean(b.innerText), handle: tag(b) })), value: pressed ? clean(pressed.innerText) : '' });
  });
  return out;
}
"""

_SUBMIT = re.compile(r"^\s*(submit( application)?|apply( now)?|send application|submit)\s*$", re.I)


class Hooks:
    """Callbacks so the web app can record progress without this module knowing about the database."""

    def state(self, app_id: int, state: str, message: str) -> None: ...

    def confirmed(self, app_id: int, matched: str, screenshot: str | None) -> None: ...


RUNS: dict[int, dict] = {}
FINISHED = {"confirmed", "failed", "closed", "stopped", "timed_out"}


def get_state(app_id: int) -> dict | None:
    r = RUNS.get(app_id)
    return {k: v for k, v in r.items() if k != "task"} if r else None


def active_run() -> int | None:
    return next((i for i, r in RUNS.items() if r["state"] not in FINISHED), None)


def _set(app_id: int, state: str, message: str, hooks: Hooks | None = None, **extra) -> None:
    r = RUNS.setdefault(app_id, {})
    r.update(state=state, message=message, updated_at=time.time(), **extra)
    if hooks:
        hooks.state(app_id, state, message)


def _label(c: dict) -> str:
    return re.sub(r"\s+", " ", c["label"]).strip(" *\u2731") or "(unlabelled question)"


async def _collect(page) -> list[dict]:
    return await page.evaluate(COLLECT_JS)


def _loc(page, handle: str):
    return page.locator(f'[data-jd="{handle}"]')


async def _combobox_pick(page, c: dict, want: str, kind: str) -> bool:
    loc = _loc(page, c["handle"])
    await loc.scroll_into_view_if_needed()
    await loc.click()
    if kind == "text":
        await loc.press_sequentially(want[:12], delay=25)
    options = page.locator('[role="option"]')
    try:
        await options.first.wait_for(timeout=2500)
    except Exception:
        pass
    texts = [t.strip() for t in await options.all_inner_texts()]
    idx = pick_option(texts, want, kind)
    if idx is None:
        await page.keyboard.press("Escape")
        return False
    await options.nth(idx).click()
    await page.wait_for_timeout(150)
    return True


async def fill_form(page, profile: dict, resume_path: str | None, cover_note: str = "") -> dict:
    """Fill what the profile covers. Returns {"filled": [...], "needs": [...]} where needs lists what the user must still do."""
    filled, skipped = [], []
    attached = False
    page.set_default_timeout(6000)  # a widget we can't drive must fail fast and be left to the user
    controls = await _collect(page)

    if resume_path:
        files = [c for c in controls if c["kind"] == "file"]
        target = next((c for c in files if re.search(r"resume|\bcv\b|curriculum", c["label"], re.I)), files[0] if files else None)
        if target:
            await _loc(page, target["handle"]).set_input_files(resume_path)
            filled.append("Resume attached")
            attached = True
            await page.wait_for_timeout(2500)  # some forms read the resume and pre-fill fields
            controls = await _collect(page)

    for c in controls:
        label = _label(c)
        kind = c["kind"]
        try:
            if kind in ("text", "textarea"):
                if c["value"].strip():
                    continue
                if kind == "textarea" and re.search(r"cover letter", c["label"], re.I):
                    value, how = (cover_note, "text") if profile.get("fill_cover_note", True) and cover_note else (None, "none")
                else:
                    value, how = answer_for(c["label"], profile)
                if value and how in ("text", "yesno"):
                    loc = _loc(page, c["handle"])
                    await loc.scroll_into_view_if_needed()
                    await loc.fill(value)
                    if (await loc.input_value()).strip():  # autocomplete boxes wipe text that wasn't picked from their list
                        filled.append(label)
            elif kind == "select":
                if c["value"]:
                    continue
                value, how = answer_for(c["label"], profile)
                idx = pick_option(c["options"], value, how) if value else None
                if idx is not None:
                    await _loc(page, c["handle"]).select_option(index=idx)
                    filled.append(label)
            elif kind == "combobox":
                if c["value"]:
                    continue
                value, how = answer_for(c["label"], profile)
                if value and await _combobox_pick(page, c, value, how):
                    filled.append(label)
            elif kind in ("radio", "yesno"):
                if c["value"]:
                    continue
                value, how = answer_for(c["label"], profile)
                idx = pick_option([o["text"] for o in c["options"]], value, how) if value else None
                if idx is not None:
                    loc = _loc(page, c["options"][idx]["handle"])
                    await loc.check(force=True) if kind == "radio" else await loc.click()
                    filled.append(label)
        except Exception:
            skipped.append(label)  # a widget we couldn't drive; it will show up in "needs" below if it is required

    controls = await _collect(page)
    needs = []
    for c in controls:
        if not c["required"] or c["value"]:
            continue
        label = _label(c)
        if c["kind"] == "file":
            if attached and re.search(r"resume|\bcv\b|curriculum", c["label"], re.I):
                continue  # some forms re-render the upload box after attaching, so it looks empty again
            needs.append("Attach your resume" if re.search(r"resume|\bcv\b", c["label"], re.I) else f"Attach a file: {label.split(' ')[0] or 'required file'}")
        elif c["kind"] == "checkbox":
            needs.append(f"Read and tick yourself: {label[:90]}")
        else:
            needs.append(label[:110])
    return {"filled": filled, "needs": list(dict.fromkeys(needs))}


async def page_confirmed(page) -> str | None:
    try:
        text = await page.inner_text("body", timeout=3000)
    except Exception:
        return None
    m = CONFIRMED.search(text)
    if m:
        return m.group(0)
    return "confirmation page" if re.search(r"/(confirmation|thanks|thank-you|submitted)\b", page.url, re.I) else None


async def challenge_visible(page) -> bool:
    for sel in ('iframe[src*="bframe"]', 'iframe[title*="recaptcha challenge" i]', 'iframe[src*="hcaptcha.com"][src*="challenge"]', 'iframe[title*="hCaptcha challenge" i]'):
        loc = page.locator(sel)
        for i in range(await loc.count()):
            box = await loc.nth(i).bounding_box()
            if box and box["height"] > 120 and await loc.nth(i).is_visible():
                return True
    return False


async def _click_submit(page) -> bool:
    for role in ("button", "link"):
        btns = page.get_by_role(role, name=_SUBMIT)
        for i in range(await btns.count()):
            b = btns.nth(i)
            if await b.is_visible() and await b.is_enabled():
                await b.scroll_into_view_if_needed()
                await b.click()
                return True
    return False


async def _watch(page, app_id: int, hooks: Hooks, seconds: int) -> str | None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        if page.is_closed():
            return None
        found = await page_confirmed(page)
        if found:
            return found
        await asyncio.sleep(2)
    return "timeout"


async def run(app_id: int, apply_url: str, profile: dict, resume_path: str | None, cover_note: str, submit: bool, shot_path: str, hooks: Hooks) -> None:
    from playwright.async_api import async_playwright

    _set(app_id, "starting", "Opening Chrome…", hooks, needs=[], filled=[])
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(channel=CHANNEL, headless=HEADLESS)
            try:
                page = await browser.new_page(no_viewport=not HEADLESS)
                await page.goto(apply_url, wait_until="domcontentloaded", timeout=45000)
                await page.wait_for_selector("input, textarea", timeout=30000)
                await page.wait_for_timeout(1500)
                _set(app_id, "filling", "Filling in the form from your profile…", hooks)
                result = await fill_form(page, profile, resume_path, cover_note)
                _set(app_id, "filling", f"Filled {len(result['filled'])} field(s).", None, filled=result["filled"], needs=result["needs"])

                if result["needs"] or not submit:
                    why = ("These still need you: " + "; ".join(result["needs"][:6])) if result["needs"] else "Review the form, then click Submit."
                    _set(app_id, "ready_for_you", f"Chrome is open with the form filled. {why}", hooks, filled=result["filled"], needs=result["needs"])
                else:
                    _set(app_id, "submitting", "Everything is filled. Submitting…", hooks)
                    if not await _click_submit(page):
                        _set(app_id, "ready_for_you", "Couldn't find the Submit button. Please click it in the Chrome window.", hooks)
                    else:
                        deadline = time.time() + 40
                        while time.time() < deadline and not await page_confirmed(page):
                            if await challenge_visible(page):
                                _set(app_id, "ready_for_you", "The site is asking you to complete a check (captcha). Please do it in the Chrome window.", hooks)
                                break
                            await asyncio.sleep(1.5)
                        else:
                            if not await page_confirmed(page):
                                _set(app_id, "ready_for_you", "Submitted, but no confirmation appeared yet. Check the Chrome window for questions or a verification code.", hooks)

                matched = await page_confirmed(page) or await _watch(page, app_id, hooks, WATCH_SECONDS)
                if matched and matched != "timeout":
                    shot = None
                    try:
                        await page.screenshot(path=shot_path, full_page=True)
                        shot = shot_path
                    except Exception:
                        pass
                    _set(app_id, "confirmed", f"The company's page confirmed the application: “{matched}”.", None)
                    hooks.confirmed(app_id, matched, shot)
                    await asyncio.sleep(3)
                else:
                    _set(app_id, "timed_out" if matched == "timeout" else "closed",
                         "Stopped waiting for a confirmation page. If you did submit it, mark it as submitted yourself." if matched == "timeout"
                         else "The Chrome window was closed before a confirmation page appeared. If you did submit, mark it as submitted yourself.", hooks)
            finally:
                await browser.close()
    except asyncio.CancelledError:
        _set(app_id, "stopped", "Stopped. Nothing was submitted by the dashboard.", hooks)
        raise
    except Exception as exc:
        msg = str(exc).split("\n")[0][:200]
        if "Executable doesn't exist" in str(exc) or "chrome" in msg.lower() and "not found" in msg.lower():
            msg = "Google Chrome wasn't found on this computer"
        _set(app_id, "failed", f"Couldn't complete the automatic step ({type(exc).__name__}: {msg}). You can still apply yourself.", hooks)
    finally:
        if resume_path:
            shutil.rmtree(Path(resume_path).parent, ignore_errors=True) if Path(resume_path).parent.name.startswith("jobdash-") else Path(resume_path).unlink(missing_ok=True)


def start(app_id: int, apply_url: str, profile: dict, resume_path: str | None, cover_note: str, submit: bool, shot_path: str, hooks: Hooks) -> dict:
    task = asyncio.get_running_loop().create_task(run(app_id, apply_url, profile, resume_path, cover_note, submit, shot_path, hooks))
    RUNS[app_id] = {"state": "starting", "message": "Starting…", "needs": [], "filled": [], "updated_at": time.time(), "task": task}
    return get_state(app_id)


def stop(app_id: int) -> bool:
    r = RUNS.get(app_id)
    if r and r["state"] not in FINISHED and r.get("task"):
        r["task"].cancel()
        return True
    return False
