import threading
from typing import Any, Dict, List

import env
from constants import GEMINI_MODEL_OPTIONS, DEFAULT_GEMINI_MODEL


model_request_slot = threading.BoundedSemaphore(max(env.MAX_CONCURRENT_MODEL_REQUESTS, 1))


def get_model_candidates(role: str, selected_model: str = None) -> List[Dict[str, Any]]:
    candidates = []
    if role == "video":
        if env.GEMINI_API_KEY:
            models = list(env.GEMINI_VIDEO_MODELS)
            if selected_model:
                models = [selected_model] + [model for model in models if model != selected_model]
            candidates.extend(
                {"provider": "gemini", "name": "Google Gemini", "model": model, "role": role}
                for model in models
            )
        return candidates

    gemini_models = env.GEMINI_ASR_MODELS if role == "audio" else env.GEMINI_TEXT_MODELS
    if selected_model:
        gemini_models = [selected_model] + [model for model in gemini_models if model != selected_model]
    if env.GEMINI_API_KEY and env.GEMINI_BASE_URL:
        candidates.extend(
            {
                "provider": "gemini",
                "name": "Google Gemini",
                "base_url": env.GEMINI_BASE_URL,
                "api_key": env.GEMINI_API_KEY,
                "model": model,
                "role": role,
            }
            for model in gemini_models
        )

    openrouter_models = env.OPENROUTER_ASR_MODELS if role == "audio" else env.OPENROUTER_TEXT_MODELS
    if env.OPENROUTER_API_KEY and env.OPENROUTER_BASE_URL:
        candidates.extend(
            {
                "provider": "openrouter",
                "name": "OpenRouter",
                "base_url": env.OPENROUTER_BASE_URL,
                "api_key": env.OPENROUTER_API_KEY,
                "model": model,
                "role": role,
            }
            for model in openrouter_models
        )
    return candidates


def get_gemini_model_settings() -> Dict[str, Any]:
    """Return public model choices and availability without exposing credentials."""
    return {
        "configured": bool(env.GEMINI_API_KEY and env.GEMINI_BASE_URL),
        "default_model": DEFAULT_GEMINI_MODEL,
        "models": [dict(option) for option in GEMINI_MODEL_OPTIONS],
    }


def is_retryable_error(error: Exception) -> bool:
    message = str(error).upper()
    return any(marker in message for marker in ("429", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE"))


def public_capability_manifest() -> Dict[str, Any]:
    return {
        role: [
            {"provider": item["provider"], "model": item["model"], "role": role}
            for item in get_model_candidates(role)
        ]
        for role in ("audio", "video", "text")
    }
