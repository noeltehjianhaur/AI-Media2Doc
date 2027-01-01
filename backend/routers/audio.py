# -*- coding: UTF-8 -*-
from fastapi import APIRouter, BackgroundTasks
import base64
import mimetypes
import os
import time
import uuid
import requests
from openai import OpenAI

from constants import AsrTaskStatus
from models import FileNameRequest, ProcessingMode
from core.exceptions import BusinessException, ExternalServiceException
from core.response import success_response, APIResponse
from config.log import get_logger
import env
from services.gemini_video import analyze_video
from services.model_routing import get_model_candidates, is_retryable_error, model_request_slot
from services.provider_usage import provider_usage_service
from utils.s3 import delete_object, generate_download_url

router = APIRouter(prefix="/audio", tags=["Audio"])
logger = get_logger(__name__)
ASR_TASKS = {}

# Language auto-detection is delegated to the model; the transcript keeps the spoken language.
TRANSCRIPTION_PROMPT = (
    "Transcribe this audio accurately. Return only the spoken text."
)


def get_asr_providers(selected_model=None):
    """Ordered ASR providers: Gemini first, OpenRouter as fallback."""
    return get_model_candidates("audio", selected_model=selected_model)


def _usage_metadata(response):
    usage = getattr(response, "usage_metadata", None)
    if usage is None:
        return {}
    if hasattr(usage, "model_dump"):
        return usage.model_dump(exclude_none=True)
    return {
        key: value
        for key, value in vars(usage).items()
        if not key.startswith("_") and value is not None
    }


def transcribe_audio(filename, selected_model=None):
    """Download the uploaded MP3 from object storage and transcribe it via the LLM providers."""
    providers = get_asr_providers(selected_model)
    if not providers:
        raise ExternalServiceException(
            "ASR",
            "Configure GEMINI_API_KEY/GEMINI_MODEL_ID or OPENROUTER_API_KEY/OPENROUTER_MODEL_ID",
        )

    download_url = generate_download_url(filename)
    audio_response = requests.get(download_url, timeout=120)
    audio_response.raise_for_status()
    audio_bytes = audio_response.content
    mime_type = mimetypes.guess_type(filename)[0] or "audio/mpeg"
    audio_format = "wav" if os.path.splitext(filename)[1].lower() == ".wav" else "mp3"
    audio_data = base64.b64encode(audio_bytes).decode("ascii")
    openai_messages = [
        {
            "role": "user",
            "content": [
                {"type": "text", "text": TRANSCRIPTION_PROMPT},
                {
                    "type": "input_audio",
                    "input_audio": {"data": audio_data, "format": audio_format},
                },
            ],
        }
    ]

    last_error = None
    for provider in providers:
        provider_name = provider["name"]
        model_id = provider["model"]
        for attempt in range(3):
            try:
                with model_request_slot:
                    if provider["provider"] == "gemini":
                        try:
                            from google import genai
                            from google.genai import types
                        except ImportError as error:
                            raise ExternalServiceException(
                                "ASR", "google-genai is not installed"
                            ) from error

                        response = genai.Client(api_key=provider["api_key"]).models.generate_content(
                            model=model_id,
                            contents=[
                                types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                                TRANSCRIPTION_PROMPT,
                            ],
                        )
                        text = (response.text or "").strip()
                        usage_data = _usage_metadata(response)
                    else:
                        response = OpenAI(
                            base_url=provider["base_url"],
                            api_key=provider["api_key"],
                            max_retries=0,
                        ).chat.completions.create(
                            model=model_id, messages=openai_messages, timeout=90
                        )
                        text = (response.choices[0].message.content or "").strip()
                        usage = getattr(response, "usage", None)
                        usage_data = usage.model_dump(exclude_none=True) if usage else {}
                if not text:
                    raise ExternalServiceException(
                        "ASR",
                        "No spoken text was detected in the extracted audio",
                    )
                return text, {
                    "provider": provider_name,
                    "model": model_id,
                    **usage_data,
                }
            except Exception as error:
                last_error = error
                is_transient = is_retryable_error(error)
                if not is_transient or attempt == 2:
                    logger.warning(f"{provider_name} transcription failed: {error}")
                    break

                retry_delay = 10 * (attempt + 1)
                logger.warning(
                    f"{provider_name} is temporarily unavailable; retrying in "
                    f"{retry_delay} seconds (attempt {attempt + 2}/3)"
                )
                time.sleep(retry_delay)

    raise ExternalServiceException("ASR", f"All providers failed: {last_error}")


def create_transcription_record(
    filename,
    processing_mode=ProcessingMode.AUDIO,
    source_type="upload",
    original_name=None,
    source_url=None,
    keep_source_media=False,
    model=None,
):
    if (
        ProcessingMode(processing_mode) == ProcessingMode.AUDIO_VIDEO
        and filename.lower().endswith((".mp3", ".wav", ".m4a", ".aac", ".flac"))
    ):
        raise BusinessException("Audio + Video mode requires a video source")
    task_id = f"asr-{uuid.uuid4()}"
    ASR_TASKS[task_id] = {
        "status": "queued",
        "text": None,
        "visual_analysis": None,
        "usage": {},
        "error": None,
        "processing_mode": ProcessingMode(processing_mode).value,
        "source_type": source_type,
        "original_name": original_name or filename,
        "source_url": source_url,
        "filename": filename,
        "keep_source_media": keep_source_media,
        "model": model,
        "created_at": int(time.time()),
    }
    return task_id


def run_transcription_task(task_id, filename):
    """Run provider calls after task creation so the client can poll safely."""
    task = ASR_TASKS[task_id]
    task["status"] = "processing"
    try:
        if task["processing_mode"] == ProcessingMode.AUDIO_VIDEO.value:
            visual_analysis, usage = analyze_video(
                filename=filename or None,
                source_url=None if filename else task.get("source_url"),
                selected_model=task.get("model"),
            )
            task["visual_analysis"] = visual_analysis
            task["text"] = visual_analysis["segments"]
        else:
            task["text"], usage = transcribe_audio(filename, task.get("model"))
        task["usage"] = usage
        task["status"] = "completed"
        task["completed_at"] = int(time.time())
        provider_usage_service.invalidate()
        logger.info(f"Transcription task {task_id} completed successfully")
    except Exception as error:
        logger.error(f"Transcription task {task_id} failed: {error}")
        task["status"] = "failed"
        task["error"] = str(error)
    finally:
        if filename and filename.startswith("temporary/") and not task["keep_source_media"]:
            for cleanup_attempt in range(3):
                try:
                    delete_object(filename)
                    task["source_deleted"] = True
                    break
                except Exception as cleanup_error:
                    task["source_deleted"] = False
                    task["cleanup_error"] = str(cleanup_error)
                    logger.warning(
                        f"Unable to delete temporary object {filename} "
                        f"(attempt {cleanup_attempt + 1}/3): {cleanup_error}"
                    )
                    if cleanup_attempt < 2:
                        time.sleep(cleanup_attempt + 1)


@router.post("/transcription-tasks", response_model=APIResponse)
async def create_transcription_task(
    request: FileNameRequest, background_tasks: BackgroundTasks
):
    """创建音频转写任务

    RESTful路径: POST /api/v1/audio/transcription-tasks
    """
    logger.info(f"Creating transcription task for file: {request.filename}")

    try:
        task_id = create_transcription_record(
            request.filename,
            processing_mode=request.processing_mode,
            original_name=request.original_name,
            keep_source_media=request.keep_source_media,
            model=request.model,
        )
        background_tasks.add_task(run_transcription_task, task_id, request.filename)

        logger.info(f"Transcription task created successfully with ID: {task_id}")

        return success_response(
            data={"task_id": task_id}, message="Transcription task created successfully"
        )

    except ExternalServiceException:
        raise
    except requests.RequestException as e:
        logger.error(f"Request failed when creating transcription task: {str(e)}")
        raise ExternalServiceException("ASR", f"Request failed: {str(e)}")
    except Exception as e:
        logger.error(f"Unexpected error when creating transcription task: {str(e)}")
        raise BusinessException(f"Failed to create transcription task: {str(e)}")


@router.get("/transcription-tasks/{task_id}", response_model=APIResponse)
async def get_transcription_task(task_id: str):
    """获取音频转写任务状态

    RESTful路径: GET /api/v1/audio/transcription-tasks/{task_id}
    """
    logger.info(f"Querying transcription task status: {task_id}")

    try:
        if task_id not in ASR_TASKS:
            logger.error(f"Transcription task {task_id} not found")
            return success_response(
                data={"status": AsrTaskStatus.FAILED.value, "result": None},
                message="Transcription task not found",
            )

        task = ASR_TASKS[task_id]
        if task["status"] in {"queued", "processing"}:
            return success_response(
                data={
                    "status": AsrTaskStatus.RUNNING.value,
                    "lifecycle_status": task["status"],
                    "processing_mode": task["processing_mode"],
                    "result": None,
                },
                message="Transcription in progress",
            )

        if task["status"] == "failed":
            return success_response(
                data={
                    "status": AsrTaskStatus.FAILED.value,
                    "lifecycle_status": task["status"],
                    "processing_mode": task["processing_mode"],
                    "result": None,
                    "error": task["error"] or "Transcription failed",
                },
                message=task["error"] or "Transcription failed",
            )

        return success_response(
            data={
                "status": AsrTaskStatus.FINISHED.value,
                "lifecycle_status": task["status"],
                "processing_mode": task["processing_mode"],
                "result": task["text"]
                if isinstance(task["text"], list)
                else [{"start_time": 0, "end_time": 0, "text": task["text"]}],
                "visual_analysis": task["visual_analysis"],
                "usage": task["usage"],
                "source_deleted": task.get("source_deleted", False),
            },
            message="Transcription completed",
        )

    except Exception as e:
        logger.error(
            f"Unexpected error when querying transcription task {task_id}: {str(e)}"
        )
        raise BusinessException(f"Failed to query transcription task: {str(e)}")
