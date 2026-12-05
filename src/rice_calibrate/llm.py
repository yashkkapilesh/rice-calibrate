"""Optional bring-your-own-key coaching commentary (``--llm``). Never runs by default.

What is sent: the aggregate numbers only (overall, per-team and per-PM calibration, the
reliability bins and the deterministic advice headings). PM names are replaced by "PM A",
"PM B"... unless ``--llm-names`` is passed. Initiative names, notes, ids and raw rows are
never sent. The model writes commentary; it cannot change any number.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from .models import Report
from .report.jsonout import bin_dict, group_dict

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
TIMEOUT = 60
MAX_CHARS = 2000

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]

SYSTEM = (
    "You are a forecasting coach for product managers. You get calibration statistics for a "
    "team's past RICE or ICE estimates (Brier score, hit rate vs stated confidence, impact "
    "bias as estimated/actual, reach bias, effort overrun). Write 4 to 6 short plain-English "
    "bullet points: what the pattern means, the most likely causes, and one concrete habit "
    "to change next planning cycle. Be kind and specific; critique estimates, never people. "
    "Do not restate every number and do not invent numbers that are not in the data."
)


class LLMError(RuntimeError):
    pass


def detect_provider(explicit: str | None = None) -> str | None:
    if explicit and explicit != "auto":
        return explicit
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return None


def build_payload(report: Report, names: bool = False) -> dict[str, Any]:
    """The exact data sent to the model (aggregates only)."""
    alias: dict[str, str] = {}

    def pm(name: str) -> str:
        if names:
            return name
        if name not in alias:
            alias[name] = f"PM {chr(65 + len(alias) % 26)}"
        return alias[name]

    pms = []
    for g in report.by_pm:
        d = group_dict(g)
        d["name"] = pm(g.name)
        pms.append(d)
    return {
        "method": report.dataset.method,
        "finding": report.title,
        "overall": group_dict(report.overall),
        "teams": [group_dict(g) for g in report.by_team],
        "pms": pms,
        "bins": [bin_dict(b) for b in report.bins if b.n],
        "rank_correlation": report.rank_correlation,
        "deterministic_advice": [h for h, _ in report.advice],
    }


def _check_url(url: str) -> None:
    u = urlparse(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise LLMError(f"refusing non-HTTPS endpoint: {url} (http is allowed for localhost only)")


def _http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    _check_url(url)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (scheme checked)
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return json.loads(resp.read(5 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:  # network, HTTP or JSON errors; never echo headers (keys)
        raise LLMError(f"LLM request failed: {type(exc).__name__}: {exc}") from None


def request(provider: str, model: str | None, prompt: str,
            transport: Transport | None = None) -> tuple[str, str]:
    """Send the prompt; return (reply text, model used)."""
    post = transport or _http_post
    env_model = os.environ.get("RICE_CALIBRATE_MODEL")
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        model = model or env_model or DEFAULT_ANTHROPIC_MODEL
        resp = post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 900, "system": SYSTEM,
                     "messages": [{"role": "user", "content": prompt}]})
        text = "".join(b.get("text", "") for b in resp.get("content", []) if isinstance(b, dict))
        return text, model
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        model = model or env_model or os.environ.get("OPENAI_MODEL")
        if not model:
            raise LLMError("set --model, RICE_CALIBRATE_MODEL or OPENAI_MODEL for openai")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        resp = post(f"{base}/chat/completions", {"authorization": f"Bearer {key}"},
                    {"model": model, "temperature": 0,
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["choices"][0]["message"]["content"], model
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        model = model or env_model or os.environ.get("OLLAMA_MODEL")
        if not model:
            raise LLMError("set --model, RICE_CALIBRATE_MODEL or OLLAMA_MODEL for ollama")
        resp = post(f"{host}/api/chat", {},
                    {"model": model, "stream": False, "options": {"temperature": 0},
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["message"]["content"], model
    raise LLMError(f"unknown provider: {provider}")


def clean(text: str) -> str:
    """Plain text only, capped. The renderers escape it again on output."""
    text = "".join(ch for ch in text if ch == "\n" or ch >= " ").strip()
    if len(text) > MAX_CHARS:
        text = text[: MAX_CHARS - 1].rstrip() + "…"
    return text


def apply_llm(report: Report, provider: str | None, model: str | None = None,
              names: bool = False, transport: Transport | None = None,
              notify: Callable[[str], None] | None = None) -> None:
    provider = detect_provider(provider)
    if not provider:
        raise LLMError("--llm needs ANTHROPIC_API_KEY, OPENAI_API_KEY or OLLAMA_HOST")
    if report.overall.n == 0:
        report.llm_note = "LLM commentary: no resolved forecasts, nothing sent."
        return
    payload = build_payload(report, names)
    say = notify or (lambda msg: print(msg, file=sys.stderr))
    who = "PM names" if names else "PM names replaced by PM A, PM B..."
    say(f"rice-calibrate: sending aggregate calibration numbers to {provider} ({who}; no "
        "initiative names, notes or rows).")
    prompt = "Calibration data:\n" + json.dumps(payload, ensure_ascii=False, indent=1)
    text, used = request(provider, model, prompt, transport)
    report.llm_commentary = clean(text)
    report.llm_note = (f"Commentary written by an LLM ({provider}, {used}) from the aggregate "
                       "numbers only. Every number above is computed deterministically.")
