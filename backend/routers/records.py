import re

from fastapi import APIRouter, HTTPException

from config.log import get_logger
from core.exceptions import ExternalServiceException
from core.response import APIResponse, success_response
from models import OutputRecordRequest, PublishOutputRequest
from routers.llm import create_completion
from services.github_output import publish_bundle
from services.output_records import build_output_bundle

router = APIRouter(prefix="/records", tags=["Output records"])
logger = get_logger(__name__)


def _generate_title(request: OutputRecordRequest) -> str:
    if request.title and any(char.isalnum() for char in request.title):
        return request.title.strip()
    heading = re.match(r"^#[ \t]+([^\r\n]+)", request.generated_content.lstrip())
    if heading:
        title = heading.group(1).strip(" \t#*_`")
        if any(char.isalnum() for char in title) and title.casefold() not in (
            "document title", "untitled", "untitled record", "summary", "transcript",
            "generated content", "study notes", "mindmap", "mind map", "摘要", "学习笔记", "思维导图",
        ):
            return title[:160]
    prompt = (
        "Return only a concise 6-12 word title for this transcript. "
        "Do not use quotes or punctuation.\n\n"
        f"{str(request.transcript)[:8000]}"
    )
    try:
        response = create_completion(
            [{"role": "user", "content": prompt}],
            timeout=60,
            max_tokens=40,
            model=request.model,
        )
        title = (response.choices[0].message.content or "").strip().strip('"')
        if any(char.isalnum() for char in title) and title.lower() not in (
            "untitled", "untitled record", "summary", "transcript"
        ):
            return title
    except Exception:
        pass
    transcript = request.transcript
    if isinstance(transcript, list):
        transcript = " ".join(str(item.get("text", "")) for item in transcript if isinstance(item, dict))
    for text in (str(transcript or ""), request.generated_content):
        for line in text.splitlines():
            line = re.sub(r"^[\s#>*\-\d.)]+", "", line).strip()
            if any(char.isalnum() for char in line) and not re.fullmatch(
                r"(?:summary|transcript|generated content|mind\s*map|学习笔记|摘要|思维导图)", line, re.I
            ):
                return " ".join(line.split()[:10])[:160]
    raise HTTPException(status_code=422, detail="A meaningful title or transcript is required")


@router.post("", response_model=APIResponse)
async def create_output_record(request: OutputRecordRequest):
    title = _generate_title(request)
    bundle = build_output_bundle(
        title=title,
        processing_mode=request.processing_mode,
        transcript=request.transcript,
        generated_content=request.generated_content,
        metadata=request.metadata,
        visual_analysis=request.visual_analysis,
        screenshots=request.screenshots,
        folder_name=request.folder_name,
    )
    publication = None
    if request.publish:
        try:
            result = publish_bundle(bundle["files"], f"Add transcript record: {title}")
            for key in ("output_path", "files", "manifest"):
                if key in result:
                    bundle[key] = result.pop(key)
            publication = {"status": "published", **result}
        except Exception as error:
            if isinstance(error, ExternalServiceException):
                error_message = error.message
                logger.error("GitHub publication failed: %s", error_message)
            else:
                error_message = f"Unexpected error while publishing output ({type(error).__name__})"
                logger.error("GitHub publication failed (%s)", type(error).__name__)
            publication = {
                "status": "failed",
                "error_code": "github_publication_failed",
                "error_message": error_message,
            }
    return success_response(
        data={
            "title": bundle["title"],
            "output_path": bundle["output_path"],
            "files": bundle["files"],
            "manifest": bundle["manifest"],
            "publication": publication,
        },
        message="Output record created",
    )


@router.post("/publish", response_model=APIResponse)
async def retry_output_publication(request: PublishOutputRequest):
    publication = publish_bundle(request.files, f"Add transcript record: {request.title}")
    return success_response(
        data={"status": "published", **publication},
        message="Output record published",
    )
