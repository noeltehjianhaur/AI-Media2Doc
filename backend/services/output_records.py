import base64
import binascii
import html
import json
import re
import threading
import unicodedata
from datetime import datetime, timezone
from typing import Any, Dict, Optional


_sequences: Dict[str, int] = {}
_sequence_lock = threading.Lock()
_MANIFEST_START = '<script type="application/json" id="record-manifest">'
_MANIFEST_END = "</script>"


def sanitize_title(title: str) -> str:
    normalized = unicodedata.normalize("NFKC", title).lower()
    words = re.findall(r"[^\W_]+", normalized, flags=re.UNICODE)[:12]
    return "-".join(words)[:90].strip("-") or "untitled-record"


def _utc_datetime(value: Any) -> Optional[datetime]:
    if not isinstance(value, str):
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed.astimezone(timezone.utc)
    except ValueError:
        return None


def _transcript_text(transcript: Any) -> str:
    if isinstance(transcript, list):
        return "\n".join(str(item.get("text", "")) for item in transcript if isinstance(item, dict))
    return str(transcript or "")


def _metadata_lines(metadata: Dict[str, Any]) -> list[str]:
    lines = [f"Created UTC: {metadata['created_at']}", f"Source mode: {metadata['processing_mode']}"]
    if metadata.get("recording_date"):
        lines.append(f"Recording UTC: {metadata['recording_date']}")
    if metadata.get("source_type") == "link" and metadata.get("source_url"):
        lines.append(f"Source URL: {metadata['source_url']}")
    elif metadata.get("original_name"):
        lines.append(f"Original file: {metadata['original_name']}")
    for key in ("language_1", "language_2", "detected_language", "target_language", "content_style", "model"):
        if metadata.get(key):
            lines.append(f"{key.replace('_', ' ').title()}: {metadata[key]}")
    return lines


def _render_flowchart_svg(edges: list[dict]) -> str:
    if not edges:
        return ""
    height = max(120, len(edges) * 90 + 30)
    parts = [
        f'<svg role="img" aria-label="Process flowchart" xmlns="http://www.w3.org/2000/svg" '
        f'width="720" height="{height}" viewBox="0 0 720 {height}">',
    ]
    for index, edge in enumerate(edges):
        y = 20 + index * 90
        source = html.escape(str(edge.get("source", "")))
        target = html.escape(str(edge.get("target", "")))
        label = html.escape(str(edge.get("label", "")))
        parts.extend([
            f'<rect x="20" y="{y}" width="250" height="48" rx="4"/>',
            f'<text x="35" y="{y + 29}">{source}</text>',
            f'<line x1="270" y1="{y + 24}" x2="445" y2="{y + 24}"/>',
            f'<text x="300" y="{y + 17}">{label}</text>',
            f'<rect x="445" y="{y}" width="250" height="48" rx="4"/>',
            f'<text x="460" y="{y + 29}">{target}</text>',
        ])
    return "".join(parts) + "</svg>"


def _mindmap_svg(content: str) -> str:
    """Render Markdown mind-map outlines as inert SVG, never as model-supplied HTML."""
    lines = content.splitlines()
    nodes = []
    active_level = None
    for line in lines:
        heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if heading:
            label = heading.group(2).strip("*_ ")
            if re.search(r"mind[\s-]*map|思维导图|思維導圖", label, re.I):
                active_level = len(heading.group(1))
                nodes.append((0, label))
                continue
            if active_level is not None:
                depth = len(heading.group(1)) - active_level
                if depth <= 0:
                    active_level = None
                else:
                    nodes.append((depth, label))
            continue
        if active_level is not None:
            bullet = re.match(r"^(\s*)(?:[-*+]|\d+[.)])\s+(.+?)\s*$", line)
            if bullet:
                nodes.append((1 + len(bullet.group(1).expandtabs(2)) // 2, bullet.group(2)))
    if len(nodes) < 2:
        return ""
    nodes = nodes[:100]
    width = 900
    parts = [
        f'<svg role="img" aria-label="Mind map" xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {width} {len(nodes) * 54 + 10}">'
    ]
    ancestors = {}
    for index, (depth, label) in enumerate(nodes):
        depth = min(depth, 6)
        x, y = 10 + depth * 100, 10 + index * 54
        if depth:
            parent = next((ancestors[d] for d in range(depth - 1, -1, -1) if d in ancestors), None)
            if parent:
                px, py = parent
                parts.append(f'<path d="M {px + 15} {py + 36} V {y + 18} H {x}" '
                             'fill="none" stroke="#52647a"/>')
        ancestors = {d: point for d, point in ancestors.items() if d < depth}
        ancestors[depth] = (x, y)
        label = html.escape(re.sub(r"[*_`]", "", label)[:75])
        parts.append(f'<rect x="{x}" y="{y}" width="{width - x - 10}" height="36" rx="8"/>'
                     f'<text x="{x + 10}" y="{y + 23}">{label}</text>')
    return "".join(parts) + "</svg>"


def _manifest_json(manifest: Dict[str, Any]) -> str:
    return (json.dumps(manifest, ensure_ascii=True, sort_keys=True)
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


def replace_manifest(document: str, manifest: Dict[str, Any]) -> str:
    start = document.index(_MANIFEST_START) + len(_MANIFEST_START)
    end = document.index(_MANIFEST_END, start)
    return document[:start] + _manifest_json(manifest) + document[end:]


def read_manifest(document: str) -> Dict[str, Any]:
    start = document.index(_MANIFEST_START) + len(_MANIFEST_START)
    return json.loads(document[start:document.index(_MANIFEST_END, start)])


def build_output_bundle(
    title: str,
    processing_mode: str,
    transcript: Any,
    generated_content: str,
    metadata: Dict[str, Any],
    visual_analysis: Optional[Dict[str, Any]] = None,
    screenshots: Optional[list[Dict[str, Any]]] = None,
    folder_name: Optional[str] = None,
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    created = _utc_datetime(metadata.get("created_at")) or now
    recording = _utc_datetime(metadata.get("recording_date"))
    date = recording or created
    mode = getattr(processing_mode, "value", processing_mode)
    complete_metadata = {**metadata, "created_at": created.isoformat(), "processing_mode": mode}
    if complete_metadata.get("source_type") != "link":
        complete_metadata.pop("source_url", None)
    if recording:
        complete_metadata["recording_date"] = recording.isoformat()
    elif "recording_date" in complete_metadata:
        complete_metadata.pop("recording_date")
    directory = f"records/audio-video/{date:%Y/%m}"
    if folder_name:
        if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9_-]{0,62}[A-Za-z0-9])?", folder_name):
            raise ValueError("Invalid folder name")
    base = f"{directory}/{folder_name or sanitize_title(title)}-{date:%Y%m%d-%H%M%S}"
    with _sequence_lock:
        sequence = _sequences.get(base, 0)
        _sequences[base] = sequence + 1
    output_path = f"{base}-{sequence:02d}/index.html"
    manifest = {
        "title": title, "output_path": output_path, "metadata": complete_metadata,
        "files": {output_path: None}, "publication_commit_sha": None,
    }
    segments = []
    visual = visual_analysis or {}
    for segment in visual.get("segments", []):
        start = int(segment.get("start_time", 0)) // 1000
        context = " ".join(value for value in (
            str(segment.get("text", "")).strip(), str(segment.get("on_screen_text", "")).strip(),
            ", ".join(segment.get("visual_actions", [])),
        ) if value)
        segments.append(f"<li><time>{start // 60:02d}:{start % 60:02d}</time> {html.escape(context)}</li>")
    figures = []
    for screenshot in screenshots or []:
        match = re.fullmatch(r"data:image/(jpeg|png);base64,([A-Za-z0-9+/=]+)", str(screenshot.get("data_url", "")))
        if not match:
            continue
        try:
            image = base64.b64decode(match.group(2), validate=True)
            if not (image.startswith(b"\xff\xd8\xff") if match.group(1) == "jpeg"
                    else image.startswith(b"\x89PNG\r\n\x1a\n")):
                continue
            timestamp = int(screenshot.get("timestamp", 0))
        except (binascii.Error, ValueError, TypeError):
            continue
        figures.append(f'<figure><img src="{html.escape(match.group(0), quote=True)}" '
                       f'alt="Frame at {timestamp} seconds"><figcaption>Frame at '
                       f'{timestamp // 60:02d}:{timestamp % 60:02d}</figcaption></figure>')
    meta_rows = "".join(f"<li>{html.escape(line)}</li>" for line in _metadata_lines(complete_metadata))
    displayed_content = re.sub(r"#image\[\d+\]", "", generated_content)
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title><style>body{{max-width:900px;margin:32px auto;padding:0 20px;font:16px/1.6 sans-serif;color:#182231}}h1,h2{{line-height:1.2}}time{{font-family:monospace;color:#52647a}}img,svg{{max-width:100%;height:auto}}pre{{white-space:pre-wrap}}svg text{{font:14px sans-serif;fill:#182231}}svg rect{{fill:#f7f9fc;stroke:#52647a}}svg line{{stroke:#52647a}}</style></head>
<body><h1>{html.escape(title)}</h1><ul>{meta_rows}</ul><h2>Generated content</h2><pre>{html.escape(displayed_content)}</pre>
{_mindmap_svg(displayed_content)}<h2>Visual transcript</h2><ol>{''.join(segments)}</ol>{''.join(figures)}{_render_flowchart_svg(visual.get("flowchart", []))}
<h2>Transcript</h2><pre>{html.escape(_transcript_text(transcript))}</pre>{_MANIFEST_START}{_manifest_json(manifest)}{_MANIFEST_END}</body></html>"""
    return {"title": title, "output_path": output_path, "files": {output_path: document}, "manifest": manifest}
