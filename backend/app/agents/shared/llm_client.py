"""
LLM Client — supports Gemini and VNPT SmartBot.

Provider configurable via:
1. LLM_PROVIDER env var (global default: "gemini" or "smartbot")
2. Per-call `provider` parameter
3. AI Task config in admin panel
"""
import json
import logging
import random
import threading
import time
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)

# ─── Shared Gemini Key Pool (thread-safe rotation + cooldown) ──
_key_lock = threading.Lock()
_key_cursor: int = 0
_key_cooldowns: dict[str, float] = {}  # api_key -> unix ts when cooldown ends
_model_cooldowns: dict[str, float] = {}  # model_name -> unix ts when 503 cooldown ends
DEFAULT_COOLDOWN_S = 60.0
MODEL_COOLDOWN_S = 120.0
MAX_MODEL_TRANSIENT_RETRIES = 2  # retries per model on 503/transient errors before model fallback
BACKOFF_BASE_S = 2.0  # 2s, 4s (+ jitter)


def is_key_error(err: Exception) -> bool:
    """True for key/project-scoped errors (429 quota, 401/403 auth) that should cooldown & rotate the key."""
    msg = str(err).lower()
    return any(tok in msg for tok in (
        "429", "resource_exhausted", "quota", "rate limit",
        "401", "403", "api_key", "permission_denied", "invalid",
    ))


def is_quota_error(err: Exception) -> bool:
    """True for rate-limit / quota errors (429), where another model may still have separate quota."""
    msg = str(err).lower()
    return any(tok in msg for tok in ("429", "resource_exhausted", "quota", "rate limit"))


def is_transient_model_error(err: Exception) -> bool:
    """True for model/server-side transient errors (503 high demand, 500, 504). Must NOT cooldown API keys."""
    msg = str(err).lower()
    return any(tok in msg for tok in (
        "503", "unavailable", "overloaded", "high demand",
        "500", "internal", "504", "deadline_exceeded", "timeout",
    ))


def is_model_not_found_error(err: Exception) -> bool:
    """True when a model is deprecated/unavailable (404 NOT_FOUND). Skip immediately to next fallback model."""
    msg = str(err).lower()
    return any(tok in msg for tok in ("404", "not_found", "no longer available"))


def should_rotate_key(err: Exception) -> bool:
    """Backward-compatible alias: only cooldown/rotate keys on key-scoped errors (NOT 503)."""
    return is_key_error(err)


def iter_gemini_keys() -> list[tuple[int, int, str]]:
    """Return ordered list of `(one_based_index, total_keys, api_key)` prioritizing healthy keys."""
    keys = settings.gemini_api_keys
    if not keys:
        return []
    now = time.time()
    n = len(keys)
    with _key_lock:
        start = _key_cursor % n
        ordered_indices = [(start + offset) % n for offset in range(n)]
        ready = [(i + 1, n, keys[i]) for i in ordered_indices if _key_cooldowns.get(keys[i], 0.0) <= now]
        cooling = sorted(
            [(i + 1, n, keys[i]) for i in ordered_indices if _key_cooldowns.get(keys[i], 0.0) > now],
            key=lambda item: _key_cooldowns.get(item[2], 0.0),
        )
    return ready + cooling


def mark_gemini_key_success(one_based_index: int, api_key: str) -> None:
    with _key_lock:
        global _key_cursor
        _key_cursor = one_based_index - 1
        _key_cooldowns.pop(api_key, None)


def mark_gemini_key_cooldown(api_key: str, seconds: float = DEFAULT_COOLDOWN_S) -> None:
    with _key_lock:
        global _key_cursor
        _key_cooldowns[api_key] = time.time() + seconds
        keys = settings.gemini_api_keys
        if keys and api_key in keys:
            _key_cursor = (keys.index(api_key) + 1) % len(keys)


# ─── Gemini ──────────────────────────────────────────────

DEFAULT_MODEL = "gemini-3.5-flash"

MODEL_MAP = {
    "V Flash": "gemini-3.5-flash",
    "V Swift": "gemini-3.5-flash",
    "V Pro": "gemini-3.8-flash",
    "gemini-3.1-flash-lite": "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite": "gemini-3.5-flash-lite",
    "gemini-3.5-flash": "gemini-3.5-flash",
    "gemini-3.6-flash": "gemini-3.6-flash",
    "gemini-3.7-flash": "gemini-3.7-flash",
    "gemini-3.8-flash": "gemini-3.8-flash",
    "gemini-2.5-pro": "gemini-3.8-flash",
}

# Verified live Gemini 3.x fallback chains (2.5-* models return 404 NOT_FOUND for new projects)
MODEL_FALLBACKS: dict[str, list[str]] = {
    "gemini-3.5-flash": ["gemini-3.5-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
    "gemini-3.8-flash": ["gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash"],
    "gemini-3.7-flash": ["gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"],
    "gemini-3.6-flash": ["gemini-3.6-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
    "gemini-3.5-flash-lite": ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.5-flash", "gemini-3.6-flash"],
    "gemini-3.1-flash-lite": ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash"],
}


def get_model_name(config_model: str | None) -> str:
    if not config_model:
        return DEFAULT_MODEL
    return MODEL_MAP.get(config_model, DEFAULT_MODEL)


def mark_gemini_model_cooldown(model_name: str, seconds: float = MODEL_COOLDOWN_S) -> None:
    with _key_lock:
        _model_cooldowns[model_name] = time.time() + seconds


def mark_gemini_model_success(model_name: str) -> None:
    with _key_lock:
        _model_cooldowns.pop(model_name, None)


def get_fallback_models(model_name: str) -> list[str]:
    """Return ordered deduplicated fallback chain prioritizing non-cooling models."""
    chain = MODEL_FALLBACKS.get(model_name, [model_name, "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"])
    deduped: list[str] = []
    for m in [model_name, *chain]:
        if m and m not in deduped:
            deduped.append(m)
    now = time.time()
    with _key_lock:
        ready = [m for m in deduped if _model_cooldowns.get(m, 0.0) <= now]
        cooling = sorted(
            [m for m in deduped if _model_cooldowns.get(m, 0.0) > now],
            key=lambda m: _model_cooldowns.get(m, 0.0),
        )
    return ready + cooling


def _call_gemini(
    prompt: str,
    model: str | None = None,
    temperature: float = 0,
    max_tokens: int = 4000,
    response_format: str = "text",
) -> tuple[str, int, int, float, str]:
    """Call Gemini API with multi-key rotation (for key errors), backoff retry (for 503 WITHOUT key cooldown),
    and automatic model fallback.

    Returns (text, tokens_in, tokens_out, duration, used_model).
    """
    from google import genai
    from google.genai.types import GenerateContentConfig

    primary_model = get_model_name(model)
    fallback_models = get_fallback_models(primary_model)
    last_err: Exception | None = None

    config_kwargs: dict[str, Any] = {
        "temperature": temperature,
        "max_output_tokens": max_tokens,
    }
    if response_format == "json":
        config_kwargs["response_mime_type"] = "application/json"

    for model_pos, current_model in enumerate(fallback_models):
        candidates = iter_gemini_keys()
        if not candidates:
            raise RuntimeError("Gemini API key not found. Set GEMINI_API_KEYS or API_KEY in .env")

        next_model = fallback_models[model_pos + 1] if model_pos + 1 < len(fallback_models) else None
        key_idx_ptr = 0
        key_errors_on_model = 0
        quota_only_on_model = True
        transient_retries = 0

        while key_idx_ptr < len(candidates):
            idx, total, api_key = candidates[key_idx_ptr]
            try:
                client = genai.Client(api_key=api_key)
                logger.info(
                    f"[gemini] key#{idx}/{total} model={current_model}, prompt_len={len(prompt)}, temp={temperature}"
                )
                t0 = time.time()

                response = client.models.generate_content(
                    model=current_model,
                    contents=prompt,
                    config=GenerateContentConfig(**config_kwargs),
                )
                duration = time.time() - t0

                text = response.text or ""
                usage = getattr(response, "usage_metadata", None)
                tokens_in = (getattr(usage, "prompt_token_count", 0) if usage else 0) or 0
                tokens_out = (getattr(usage, "candidates_token_count", 0) if usage else 0) or 0
                tokens_thought = (getattr(usage, "thoughts_token_count", 0) if usage else 0) or 0
                cands = getattr(response, "candidates", None) or []
                finish_reason = str(getattr(cands[0], "finish_reason", "")) if cands else ""

                mark_gemini_key_success(idx, api_key)
                mark_gemini_model_success(current_model)
                logger.info(
                    f"[gemini] key#{idx}/{total} model={current_model} "
                    f"tokens_in={tokens_in}, tokens_out={tokens_out}, thought={tokens_thought}, "
                    f"finish={finish_reason}, {duration:.1f}s"
                )
                return text, tokens_in, tokens_out, duration, current_model

            except Exception as err:
                last_err = err

                if is_key_error(err):
                    mark_gemini_key_cooldown(api_key)
                    key_errors_on_model += 1
                    if not is_quota_error(err):
                        quota_only_on_model = False
                    key_idx_ptr += 1
                    if key_idx_ptr < len(candidates):
                        next_idx = candidates[key_idx_ptr][0]
                        logger.warning(
                            f"[gemini] key#{idx}/{total} model={current_model} key-error "
                            f"({str(err)[:100]}) — cooldown {int(DEFAULT_COOLDOWN_S)}s, switching to key#{next_idx}/{total}"
                        )
                        continue
                    # Exhausted keys on this model: if it was quota (429) and another model exists, try fallback model
                    if quota_only_on_model and next_model:
                        logger.warning(
                            f"[gemini] all {total} keys hit quota on model={current_model} — "
                            f"falling back to model={next_model}"
                        )
                        break
                    raise

                if is_model_not_found_error(err) and next_model:
                    logger.warning(
                        f"[gemini] model={current_model} unavailable/404 ({str(err)[:100]}) — "
                        f"NO key cooldown, skipping to model={next_model}"
                    )
                    break

                if is_transient_model_error(err):
                    # DO NOT cooldown API key for 503 / server overload errors!
                    if transient_retries < MAX_MODEL_TRANSIENT_RETRIES:
                        delay = BACKOFF_BASE_S * (2 ** transient_retries) + random.uniform(0.1, 0.7)
                        transient_retries += 1
                        logger.warning(
                            f"[gemini] key#{idx}/{total} model={current_model} transient/503 "
                            f"({str(err)[:100]}) — NO key cooldown, retrying in {delay:.1f}s "
                            f"(retry {transient_retries}/{MAX_MODEL_TRANSIENT_RETRIES})"
                        )
                        time.sleep(delay)
                        # Shuffle to next key without marking any key cooling
                        key_idx_ptr = (key_idx_ptr + 1) % len(candidates)
                        continue
                    if next_model:
                        mark_gemini_model_cooldown(current_model)
                        logger.warning(
                            f"[gemini] model={current_model} still unavailable after "
                            f"{MAX_MODEL_TRANSIENT_RETRIES} retries — model cooldown {int(MODEL_COOLDOWN_S)}s, "
                            f"falling back to model={next_model}"
                        )
                        break
                    raise

                raise

    assert last_err is not None
    raise last_err


# ─── VNPT SmartBot ───────────────────────────────────────

def _call_smartbot(
    prompt: str,
    temperature: float = 0,
    max_tokens: int = 4000,
) -> tuple[str, int, int, float]:
    """Call VNPT SmartBot API. Returns (text, tokens_in, tokens_out, duration)."""
    import requests

    if not settings.SMARTBOT_ACCESS_TOKEN or not settings.SMARTBOT_BOT_ID:
        raise RuntimeError("SmartBot credentials not found. Set SMARTBOT_ACCESS_TOKEN and SMARTBOT_BOT_ID in .env")

    raw_token = settings.SMARTBOT_ACCESS_TOKEN.strip()
    auth_value = raw_token if raw_token.lower().startswith("bearer ") else f"Bearer {raw_token}"
    headers = {
        "Authorization": auth_value,
        "Content-Type": "application/json",
    }
    if settings.SMARTBOT_TOKEN_ID:
        headers["Token-id"] = settings.SMARTBOT_TOKEN_ID
    if settings.SMARTBOT_TOKEN_KEY:
        headers["Token-key"] = settings.SMARTBOT_TOKEN_KEY

    payload = {
        "bot_id": settings.SMARTBOT_BOT_ID,
        "sender_id": "bidfusion",
        "text": prompt,
        "input_channel": "livechat",
        "session_id": f"bf-{int(time.time())}",
        "metadata": {"button_variables": []},
    }

    logger.info(f"[smartbot] prompt_len={len(prompt)}")
    t0 = time.time()

    resp = requests.post(settings.SMARTBOT_URL, json=payload, headers=headers, timeout=90)
    duration = time.time() - t0

    if resp.status_code != 200:
        raise RuntimeError(f"SmartBot API error {resp.status_code}: {resp.text[:200]}")

    # Parse SSE response: "data:{json}\n\n"
    result_text = ""
    tokens_in = 0
    tokens_out = 0
    model_name = "smartbot"

    for line in resp.text.strip().split("\n"):
        line = line.strip()
        if not line.startswith("data:"):
            continue
        try:
            event = json.loads(line[5:])
            cards = event.get("object", {}).get("sb", {}).get("card_data", [])
            for card in cards:
                text = card.get("text", "")
                if text.startswith("KQ: "):
                    text = text[4:]
                if text and card.get("type") != "chuyen_gdv":
                    result_text += text + "\n"

            usage = event.get("object", {}).get("sb", {}).get("genai_usage", {}).get("summary", {})
            if usage:
                tokens_in = usage.get("prompt_tokens", 0)
                tokens_out = usage.get("completion_tokens", 0)

            steps = event.get("object", {}).get("sb", {}).get("genai_usage", {}).get("steps", [])
            if steps:
                model_name = steps[0].get("model", "smartbot")
        except json.JSONDecodeError:
            pass

    result_text = result_text.strip()
    logger.info(f"[smartbot] model={model_name}, tokens_in={tokens_in}, tokens_out={tokens_out}, {duration:.1f}s")
    return result_text, tokens_in, tokens_out, duration


# ─── Unified interface ───────────────────────────────────

def _resolve_provider(provider: str | None, step: str | None = None) -> str:
    """Resolve which provider to use.

    Priority: explicit provider param > per-step config > global default.
    """
    if provider and provider in ("gemini", "smartbot"):
        return provider
    if step:
        from app.api.v1.monitoring import get_step_provider
        return get_step_provider(step)
    return settings.LLM_PROVIDER or "gemini"


def call_llm(
    prompt: str,
    model: str | None = None,
    system_prompt: str | None = None,
    temperature: float = 0,
    max_tokens: int = 4000,
    response_format: str = "text",
    provider: str | None = None,
    step: str | None = None,
) -> str:
    """
    Call LLM with prompt. Returns text response.

    Args:
        provider: "gemini" or "smartbot". Explicit override.
        step: Pipeline step name (e.g. "match_evidence"). Uses per-step config.
    """
    # Build full prompt
    full_prompt = ""
    if system_prompt:
        full_prompt += f"{system_prompt}\n\n"
    full_prompt += prompt
    if response_format == "json":
        full_prompt += "\n\nTrả về JSON thuần, không markdown code block."

    resolved = _resolve_provider(provider, step)

    if resolved == "smartbot":
        try:
            text, tokens_in, tokens_out, duration = _call_smartbot(full_prompt, temperature, max_tokens)
            if not text.strip():
                raise RuntimeError("SmartBot returned empty response")
            model_label = "smartbot"
        except Exception as sb_err:
            if not settings.gemini_api_key:
                raise
            logger.warning(f"[smartbot] fallback to gemini ({sb_err})")
            text, tokens_in, tokens_out, duration, used_model = _call_gemini(
                full_prompt, model, temperature, max_tokens, response_format=response_format
            )
            model_label = used_model
            resolved = "gemini_fallback"
    else:
        text, tokens_in, tokens_out, duration, used_model = _call_gemini(
            full_prompt, model, temperature, max_tokens, response_format=response_format
        )
        model_label = used_model

    # Track cost
    from app.agents.shared.cost_tracker import get_tracker
    get_tracker().log_llm(model_label, tokens_in, tokens_out, duration, detail=f"provider={resolved}")

    return text


def _parse_json_with_repair(raw_text: str) -> Any:
    """Parse JSON robustly: strip code fences, slice outermost braces, strip trailing commas."""
    import re

    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        if lines[0].strip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    start_obj = text.find("{")
    start_arr = text.find("[")
    if start_obj == -1 and start_arr == -1:
        return json.loads(text)
    start = min(s for s in [start_obj, start_arr] if s >= 0)
    end_char = "}" if text[start] == "{" else "]"
    end = text.rfind(end_char)
    candidate = text[start:end + 1] if end > start else text[start:]

    # Remove trailing commas before } or ]
    cleaned = re.sub(r",\s*([}\]])", r"\1", candidate)
    return json.loads(cleaned)


def call_llm_json(
    prompt: str,
    model: str | None = None,
    system_prompt: str | None = None,
    temperature: float = 0,
    max_tokens: int = 4000,
    provider: str | None = None,
    step: str | None = None,
) -> Any:
    """Call LLM and parse response as JSON (with native JSON mode + 1 retry with larger max_tokens on decode error)."""
    last_err: Exception | None = None
    for attempt in range(2):
        tok_limit = max_tokens if attempt == 0 else max(max_tokens * 2, 16000)
        text = call_llm(
            prompt=prompt,
            model=model,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=tok_limit,
            response_format="json",
            provider=provider,
            step=step,
        )
        try:
            return _parse_json_with_repair(text)
        except json.JSONDecodeError as err:
            last_err = err
            if attempt == 0:
                logger.warning(
                    f"[llm_json] JSON decode failed ({err}) — retrying once with max_tokens={max(max_tokens * 2, 16000)}"
                )
                continue
            raise
    assert last_err is not None
    raise last_err
