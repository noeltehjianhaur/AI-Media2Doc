# -*- coding: UTF-8 -*-

import enum


class AsrTaskStatus(enum.Enum):
    RUNNING = "running"
    FINISHED = "finished"
    FAILED = "failed"


GEMINI_MODEL_OPTIONS = (
    {
        "id": "gemini-helium",
        "name": "Gemini Helium",
        "description": "General multimodal model for text, audio, and video.",
    },
    {
        "id": "gemini-4-hydrogen",
        "name": "Gemini 4 Hydrogen",
        "description": "Current-generation multimodal model for text, audio, and video.",
    },
    {
        "id": "gemini-4-neon",
        "name": "Gemini 4 Neon",
        "description": "Higher-capability multimodal model for text, audio, and video.",
    },
    {
        "id": "gemini-4-carbon",
        "name": "Gemini 4 Carbon",
        "description": "Frontier multimodal model for text, audio, and video.",
    },
    {
        "id": "gemini-3.8-flash",
        "name": "Gemini 3.8 Flash",
        "description": "Stable multimodal Flash model for text, audio, and video.",
    },
    {
        "id": "gemini-3.6-flash",
        "name": "Gemini 3.6 Flash",
        "description": "Stable previous-generation Flash model for text, audio, and video.",
    },
    {
        "id": "gemini-3.5-flash-lite",
        "name": "Gemini 3.5 Flash-Lite",
        "description": "Lower-latency, lower-cost multimodal model for audio and video.",
    },
    {
        "id": "gemini-3.1-flash-lite",
        "name": "Gemini 3.1 Flash-Lite",
        "description": "Fast, cost-effective multimodal model for audio and video.",
    },
    {
        "id": "gemini-3.1-pro-preview",
        "name": "Gemini 3.1 Pro Preview",
        "description": "Preview multimodal model for text, audio, and video.",
        "preview": True,
    },
    {
        "id": "gemini-3-flash-preview",
        "name": "Gemini 3 Flash Preview",
        "description": "Preview multimodal Flash model for text, audio, and video.",
        "preview": True,
    },
)
GEMINI_MODEL_IDS = frozenset(option["id"] for option in GEMINI_MODEL_OPTIONS)
DEFAULT_GEMINI_MODEL = "gemini-helium"
