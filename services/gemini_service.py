import json
import os
import time
import requests
from typing import List, Dict, Optional, Any
from dotenv import load_dotenv
from groq import Groq

from utils.logging_config import log_llm_event

load_dotenv()

client = None


def get_groq_client():
    global client
    if client is None:
        key = os.getenv("GROQ_API_KEY")
        if key:
            client = Groq(api_key=key)
    return client


def call_groq_chat(
    messages: List[Dict[str, str]],
    temperature: float = 0.7,
    json_mode: bool = False,
    max_tokens: Optional[int] = None,
    agent_name: str = "synthesis",
    user_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Sends a structured multi-turn messages array to Groq Llama 3.1.
    Retries once with backoff on 429 or timeout.
    Logs metadata only (user_id, latency_ms, status, error_type) - never message content or prompts.
    """
    key = os.getenv("GROQ_API_KEY", "").strip()
    if not key:
        log_llm_event(
            agent=agent_name,
            user_id=user_id,
            latency_ms=0.0,
            status="error",
            error_type="missing_api_key",
        )
        return {"ok": False, "content": "", "error_type": "missing_api_key"}

    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }

    formatted_messages = [
        {"role": m["role"], "content": m["content"]}
        for m in messages
        if m.get("role") in ("system", "user", "assistant") and m.get("content")
    ]

    if json_mode and formatted_messages:
        if "json" not in formatted_messages[0]["content"].lower():
            formatted_messages[0]["content"] += "\nRespond strictly in valid JSON format."

    model_name = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
    payload: Dict[str, Any] = {
        "model": model_name,
        "temperature": temperature,
        "messages": formatted_messages,
    }
    if max_tokens:
        payload["max_tokens"] = max_tokens
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    last_error_type = "unknown_error"
    overall_start = time.perf_counter()

    # Try once + retry once with backoff on 429 / timeout / transient 5xx
    for attempt in range(2):
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=20)
            elapsed_ms = (time.perf_counter() - overall_start) * 1000.0

            if response.status_code == 200:
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                log_llm_event(
                    agent=agent_name,
                    user_id=user_id,
                    latency_ms=elapsed_ms,
                    status="ok",
                    model=model_name,
                )
                return {"ok": True, "content": content, "model": model_name}

            if response.status_code == 429:
                last_error_type = "rate_limit_429"
                if attempt == 0:
                    time.sleep(1.0)
                    continue
                break

            if response.status_code in (500, 502, 503, 504):
                last_error_type = f"http_{response.status_code}"
                if attempt == 0:
                    time.sleep(0.5)
                    continue
                break

            last_error_type = f"http_{response.status_code}"
            break

        except requests.Timeout:
            last_error_type = "timeout"
            if attempt == 0:
                time.sleep(1.0)
                continue
            break
        except Exception as e:
            last_error_type = type(e).__name__
            break

    elapsed_ms = (time.perf_counter() - overall_start) * 1000.0
    log_llm_event(
        agent=agent_name,
        user_id=user_id,
        latency_ms=elapsed_ms,
        status="error",
        model=model_name,
        error_type=last_error_type,
    )
    return {"ok": False, "content": "", "error_type": last_error_type}


def call_gemini(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.7,
    json_mode: bool = False,
    max_tokens: Optional[int] = None,
    history_messages: Optional[List[Dict[str, str]]] = None,
    agent_name: str = "llm_call",
    user_id: Optional[int] = None,
) -> str:
    """
    Builds a proper Groq chat messages list (system + optional DB history turns + user)
    and returns the response string (or 'Error communicating with Groq API: <type>' on failure).
    """
    messages: List[Dict[str, str]] = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    if history_messages:
        for h in history_messages:
            if h.get("role") in ("user", "assistant") and h.get("content"):
                messages.append({"role": h["role"], "content": h["content"]})
    if user_prompt:
        messages.append({"role": "user", "content": user_prompt})

    res = call_groq_chat(
        messages=messages,
        temperature=temperature,
        json_mode=json_mode,
        max_tokens=max_tokens,
        agent_name=agent_name,
        user_id=user_id,
    )
    if res["ok"]:
        return res["content"]
    return f"Error communicating with Groq API: {res.get('error_type', 'connection_failed')}"
