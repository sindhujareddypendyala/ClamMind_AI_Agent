import json
import logging
from typing import Optional

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

app_logger = logging.getLogger("calmmind.app")
llm_logger = logging.getLogger("calmmind.llm")
auth_logger = logging.getLogger("calmmind.auth")


def log_auth_event(
    event: str,
    user_id: Optional[int] = None,
    status: str = "ok",
    error_type: Optional[str] = None,
):
    """Logs auth metadata only. Never logs emails, passwords, or tokens."""
    payload = {
        "event": event,
        "user_id": user_id,
        "status": status,
    }
    if error_type:
        payload["error_type"] = error_type
    auth_logger.info(json.dumps(payload))


def log_llm_event(
    agent: str,
    user_id: Optional[int],
    latency_ms: float,
    status: str,
    model: Optional[str] = None,
    error_type: Optional[str] = None,
):
    """Logs LLM call metadata only. Never logs prompts, messages, or responses."""
    payload = {
        "agent": agent,
        "user_id": user_id,
        "latency_ms": round(latency_ms, 2),
        "status": status,
    }
    if model:
        payload["model"] = model
    if error_type:
        payload["error_type"] = error_type
    if status == "error":
        llm_logger.warning(json.dumps(payload))
    else:
        llm_logger.info(json.dumps(payload))


def log_intake_event(
    user_id: Optional[int],
    stage: str,
    filled_fields: list[str],
    parse_ok: bool,
):
    """Logs intake metadata only (stage and filled field names). Never logs message text or fact values."""
    payload = {
        "event": "intake",
        "user_id": user_id,
        "stage": stage,
        "filled_fields": sorted(filled_fields),
        "parse_ok": bool(parse_ok),
    }
    app_logger.info(json.dumps(payload))
