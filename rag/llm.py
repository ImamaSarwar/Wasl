"""
Minimal LLM client. No extra packages: plain HTTPS through urllib.

Configure in .env (copy .env.example; .env is git-ignored):
    LLM_PROVIDER=gemini            # gemini | openai_compatible
    LLM_API_KEY=...
    LLM_MODEL=gemini-3.8-flash
    LLM_BASE_URL=                  # only for openai_compatible (Groq, DeepSeek, ...), e.g. https://api.groq.com/openai/v1

What it gives the rest of the code
  - get_config()      -> Config, or None when no key/model is set (the app then falls back to template answers)
  - generate_json()   -> the model's reply text, asked to be JSON. Retries on rate limits (429) / 5xx,
                         and caches replies on disk (.llm_cache/) so re-running the eval costs no free quota.
  - Everything network-related goes through `transport`, so tests can fake it without internet.
  - Every call is logged (one JSON line) to logs/llm_calls.jsonl: model, prompt version, latency, tokens, cost,
    retries and errors - never the prompt, the answer or the key. See scripts/summarise_llm_log.py.
    WASL_LLM_LOG=off switches it off; WASL_LLM_LOG=<path> moves it. Cost needs LLM_PRICE_IN_PER_M and
    LLM_PRICE_OUT_PER_M (USD per million tokens); without them cost_usd is null.
"""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / ".llm_cache"
LOG_FILE = ROOT / "logs" / "llm_calls.jsonl"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class LLMError(Exception):
    """Anything that stops us getting an answer from the model. Never contains the API key."""


@dataclass
class Config:
    provider: str
    api_key: str
    model: str
    base_url: str = ""


def load_env(path=None):
    """Read KEY=VALUE lines from .env into os.environ (existing environment variables win)."""
    path = Path(path) if path else ROOT / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


def get_config():
    """Config from .env / environment, or None if the LLM is not set up."""
    load_env()
    provider = os.environ.get("LLM_PROVIDER", "gemini").strip().lower()
    key = os.environ.get("LLM_API_KEY", "").strip()
    model = os.environ.get("LLM_MODEL", "").strip()
    base = os.environ.get("LLM_BASE_URL", "").strip().rstrip("/")
    if not key or not model or provider not in ("gemini", "openai_compatible"):
        return None
    if provider == "openai_compatible" and not base:
        return None
    return Config(provider, key, model, base)


def _request_parts(cfg, system, user, temperature):
    """-> (url, headers, body dict) for the chosen provider."""
    if cfg.provider == "gemini":
        return (
            GEMINI_URL.format(model=cfg.model),
            {"Content-Type": "application/json", "x-goog-api-key": cfg.api_key},
            {"system_instruction": {"parts": [{"text": system}]},
             "contents": [{"role": "user", "parts": [{"text": user}]}],
             "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"}},
        )
    return (
        f"{cfg.base_url}/chat/completions",
        {"Content-Type": "application/json", "Authorization": f"Bearer {cfg.api_key}"},
        {"model": cfg.model, "temperature": temperature,
         "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
         "response_format": {"type": "json_object"}},
    )


def _extract_text(cfg, data):
    """Pull the reply text out of the provider's JSON."""
    if cfg.provider == "gemini":
        block = (data.get("promptFeedback") or {}).get("blockReason")
        if block:
            raise LLMError(f"the model blocked the prompt ({block})")
        cands = data.get("candidates") or []
        if not cands:
            raise LLMError("the model returned no candidates")
        parts = (cands[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        if not text:
            raise LLMError(f"empty reply (finishReason={cands[0].get('finishReason')})")
        return text
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise LLMError("unexpected reply format from the provider") from None


def _http_transport(url, headers, body, timeout=60):
    """Real network call. Returns (status_code, response_text)."""
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")
    except Exception as e:  # noqa: BLE001  (timeouts, DNS, TLS ...)
        raise LLMError(f"could not reach the provider: {type(e).__name__}") from None


# What the most recent generate_json call cost: latency in seconds, tokens, and whether it came from the
# disk cache (a cache hit reports the numbers recorded when the call was first made).
LAST_CALL = {"latency": 0.0, "tokens_in": 0, "tokens_out": 0, "cached": False, "measured": True}


def _usage(provider, data):
    """(tokens_in, tokens_out) from a provider reply, 0 when it does not say."""
    if provider == "gemini":
        u = data.get("usageMetadata") or {}
        tin = int(u.get("promptTokenCount") or 0)
        total = int(u.get("totalTokenCount") or 0)
        return tin, (total - tin if total else int(u.get("candidatesTokenCount") or 0))
    u = data.get("usage") or {}
    return int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0)


_HINTS = {
    400: "bad request - often a wrong model name or an unsupported option",
    401: "the API key was rejected - check LLM_API_KEY in .env",
    403: "the key is not allowed to use this model/region - check the key and model",
    404: "model not found - check LLM_MODEL (copy the exact id from AI Studio)",
    429: "rate limit reached - wait a minute, or use a lighter model (gemini-3.5-flash-lite)",
    500: "the provider had an internal error - retry in a minute or switch LLM_MODEL",
    502: "the provider is busy or down - retry in a minute or switch LLM_MODEL",
    503: "the provider is busy or down - retry in a minute or switch LLM_MODEL",
    504: "the provider timed out - retry in a minute or switch LLM_MODEL",
}


def prompt_version(system):
    """A short fingerprint of the system prompt: it changes whenever the prompt text changes."""
    return hashlib.sha256(system.encode("utf-8")).hexdigest()[:10]


def _price(name):
    try:
        return float(os.environ.get(name, "").strip())
    except ValueError:
        return None


def _log_path():
    setting = os.environ.get("WASL_LLM_LOG", "").strip()
    if setting.lower() in ("off", "0", "false", "no"):
        return None
    return Path(setting) if setting and LOG_FILE == _DEFAULT_LOG_FILE else LOG_FILE


_DEFAULT_LOG_FILE = LOG_FILE


def _log(entry):
    """Append one line to the call log. Logging must never break an answer, so every failure is swallowed."""
    try:
        path = _log_path()
        if path is None:
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def generate_json(system, user, *, config=None, transport=None, use_cache=True,
                  max_retries=3, temperature=0.0, sleep=time.sleep, purpose=None):
    """Ask the model for a JSON reply and return its text. Raises LLMError on failure.
    `purpose` names the caller in the call log (assistant, tutor, quiz_feedback ...)."""
    cfg = config or get_config()
    if cfg is None:
        raise LLMError("the LLM is not configured (set LLM_API_KEY and LLM_MODEL in .env)")
    trace = {"attempts": 0, "cached": False, "tokens_in": 0, "tokens_out": 0, "latency": 0.0}
    started = time.perf_counter()
    entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "provider": cfg.provider,
             "model": cfg.model, "purpose": purpose or "unknown", "prompt_version": prompt_version(system),
             "system_chars": len(system), "user_chars": len(user), "temperature": temperature}
    try:
        text = _generate(cfg, system, user, trace, transport=transport, use_cache=use_cache,
                         max_retries=max_retries, temperature=temperature, sleep=sleep)
    except LLMError as e:
        _log({**entry, "status": "error", "error": str(e)[:300], "cached": False, "attempts": trace["attempts"],
              "latency_s": round(time.perf_counter() - started, 3), "tokens_in": 0, "tokens_out": 0,
              "cost_usd": 0.0})
        raise
    cached = bool(trace["cached"])
    p_in, p_out = _price("LLM_PRICE_IN_PER_M"), _price("LLM_PRICE_OUT_PER_M")
    tin, tout = trace["tokens_in"], trace["tokens_out"]
    cost = 0.0 if cached else (round(tin * p_in / 1e6 + tout * p_out / 1e6, 6)
                               if p_in is not None and p_out is not None else None)
    _log({**entry, "status": "ok", "error": None, "cached": cached, "attempts": trace["attempts"],
          "latency_s": round(time.perf_counter() - started, 3),
          "first_latency_s": trace["latency"] if cached else None,
          "tokens_in": tin, "tokens_out": tout, "cost_usd": cost})
    return text


def _generate(cfg, system, user, trace, *, transport, use_cache, max_retries, temperature, sleep):
    transport = transport or _http_transport

    cache_key = hashlib.sha256(json.dumps([cfg.provider, cfg.model, system, user, temperature],
                                          ensure_ascii=False).encode("utf-8")).hexdigest()
    cache_file = CACHE_DIR / f"{cache_key}.json"
    if use_cache and cache_file.exists():
        hit = json.loads(cache_file.read_text(encoding="utf-8"))
        # replies cached before timing was recorded carry no numbers: flag them instead of reporting zeros
        LAST_CALL.update(latency=hit.get("latency", 0.0), tokens_in=hit.get("tokens_in", 0),
                         tokens_out=hit.get("tokens_out", 0), cached=True, measured="latency" in hit)
        trace.update(cached=True, tokens_in=hit.get("tokens_in", 0), tokens_out=hit.get("tokens_out", 0),
                     latency=hit.get("latency", 0.0))
        return hit["text"]

    url, headers, body = _request_parts(cfg, system, user, temperature)
    last = ""
    started = time.perf_counter()
    for attempt in range(max_retries):
        trace["attempts"] += 1
        status, text = transport(url, headers, body)
        if status == 200:
            try:
                parsed = json.loads(text)
                reply = _extract_text(cfg, parsed)
            except json.JSONDecodeError:
                raise LLMError("the provider did not return valid JSON") from None
            tin, tout = _usage(cfg.provider, parsed)
            latency = round(time.perf_counter() - started, 3)
            LAST_CALL.update(latency=latency, tokens_in=tin, tokens_out=tout, cached=False, measured=True)
            trace.update(cached=False, tokens_in=tin, tokens_out=tout, latency=latency)
            if use_cache:
                CACHE_DIR.mkdir(exist_ok=True)
                cache_file.write_text(json.dumps({"model": cfg.model, "text": reply, "latency": latency,
                                                  "tokens_in": tin, "tokens_out": tout}, ensure_ascii=False),
                                      encoding="utf-8")
            return reply
        last = f"HTTP {status}: {_HINTS.get(status, 'provider error')}"
        if status in (429, 500, 502, 503, 504) and attempt < max_retries - 1:
            sleep(4 * (attempt + 1))
            continue
        break
    raise LLMError(last)
