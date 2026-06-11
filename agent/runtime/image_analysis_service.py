from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlparse


@dataclass
class ParsedImageMaterial:
    attachment_id: str | None
    name: str
    mime_type: str | None
    source_path: str
    summary: str
    scene_description: str
    key_objects: list[str]
    event_clues: list[str]
    uncertainties: list[str]
    news_angles: list[str]


class ImageAnalysisService:
    SUPPORTED_SUFFIXES = {".jpg", ".jpeg", ".png", ".gif", ".webp"}

    def __init__(self, *, project_root: Path, llm_provider):
        self.project_root = project_root
        self.llm_provider = llm_provider

    async def analyze_attachment(self, attachment, *, user_message: str) -> ParsedImageMaterial:
        file_path = self.resolve_attachment_path(attachment.path, attachment.url)
        suffix = file_path.suffix.lower()
        if suffix not in self.SUPPORTED_SUFFIXES:
            raise ValueError(f"unsupported image type: {suffix or 'unknown'}")

        image_data_url = None
        if hasattr(self.llm_provider, "_build_image_data_url"):
            image_data_url = self.llm_provider._build_image_data_url(
                file_path=str(file_path),
                mime_type=attachment.mime_type,
            )

        analysis = await self.llm_provider.analyze_image(
            user_message=user_message,
            image_url=attachment.url,
            image_data_url=image_data_url,
            mime_type=attachment.mime_type,
            attachment_name=attachment.name,
        )

        return ParsedImageMaterial(
            attachment_id=attachment.attachment_id,
            name=attachment.name,
            mime_type=attachment.mime_type,
            source_path=str(file_path),
            summary=str(analysis.get("summary") or "").strip(),
            scene_description=str(analysis.get("sceneDescription") or "").strip(),
            key_objects=[str(item) for item in (analysis.get("keyObjects") or [])],
            event_clues=[str(item) for item in (analysis.get("eventClues") or [])],
            uncertainties=[str(item) for item in (analysis.get("uncertainties") or [])],
            news_angles=[str(item) for item in (analysis.get("newsAngles") or [])],
        )

    def resolve_attachment_path(self, path: str | None, url: str | None) -> Path:
        if path:
            candidate = self._resolve_relative_upload_path(path)
            if candidate.exists():
                return candidate

        if url:
            parsed = urlparse(url)
            if parsed.scheme in {"http", "https"}:
                candidate = self._resolve_relative_upload_path(unquote(parsed.path))
                if candidate.exists():
                    return candidate
            else:
                raw_path = Path(unquote(url))
                if raw_path.exists():
                    return raw_path

        raise ValueError("image attachment path is not accessible on server")

    def _resolve_relative_upload_path(self, raw_path: str) -> Path:
        normalized = raw_path.replace("\\", "/").strip()
        if normalized.startswith("/"):
            normalized = normalized[1:]
        candidate = (self.project_root / normalized).resolve()
        project_root_resolved = self.project_root.resolve()
        if project_root_resolved not in candidate.parents and candidate != project_root_resolved:
            raise ValueError("image path is outside project root")
        return candidate
