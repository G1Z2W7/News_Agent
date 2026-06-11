from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse, unquote

from agent.runtime.material_selector import MaterialSelector


@dataclass
class ParsedDocumentMaterial:
    attachment_id: str | None
    name: str
    mime_type: str | None
    source_path: str
    title: str
    extracted_text: str
    selected_chunks: list[str]
    summary: str
    quality_flags: list[str]


class DocumentParserService:
    SUPPORTED_SUFFIXES = {".txt", ".md", ".pdf", ".docx"}

    def __init__(self, *, project_root: Path, max_chars: int = 20000):
        self.project_root = project_root
        self.max_chars = max_chars
        self.selector = MaterialSelector()

    async def parse_attachment(self, attachment, *, user_message: str) -> ParsedDocumentMaterial:
        file_path = self.resolve_attachment_path(attachment.path, attachment.url)
        suffix = file_path.suffix.lower()
        if suffix not in self.SUPPORTED_SUFFIXES:
            raise ValueError(f"unsupported document type: {suffix or 'unknown'}")

        extracted_text = self._extract_text(file_path, suffix).strip()
        quality_flags: list[str] = []
        if not extracted_text:
            raise ValueError("document text is empty after extraction")

        if len(extracted_text) > self.max_chars:
            extracted_text = extracted_text[: self.max_chars]
            quality_flags.append("truncated")

        selected_chunks = self.selector.select_relevant_chunks(
            user_message=user_message,
            text=extracted_text,
        )
        summary = "\n\n".join(selected_chunks[:4]).strip() or extracted_text[:1200]

        return ParsedDocumentMaterial(
            attachment_id=attachment.attachment_id,
            name=attachment.name,
            mime_type=attachment.mime_type,
            source_path=str(file_path),
            title=file_path.stem,
            extracted_text=extracted_text,
            selected_chunks=selected_chunks,
            summary=summary,
            quality_flags=quality_flags,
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

        raise ValueError("document attachment path is not accessible on server")

    def _resolve_relative_upload_path(self, raw_path: str) -> Path:
        normalized = raw_path.replace("\\", "/").strip()
        if normalized.startswith("/"):
            normalized = normalized[1:]
        candidate = (self.project_root / normalized).resolve()
        project_root_resolved = self.project_root.resolve()
        if project_root_resolved not in candidate.parents and candidate != project_root_resolved:
            raise ValueError("document path is outside project root")
        return candidate

    def _extract_text(self, file_path: Path, suffix: str) -> str:
        if suffix in {".txt", ".md"}:
            return file_path.read_text(encoding="utf-8", errors="ignore")
        if suffix == ".pdf":
            return self._extract_pdf_text(file_path)
        if suffix == ".docx":
            return self._extract_docx_text(file_path)
        raise ValueError(f"unsupported document type: {suffix}")

    def _extract_pdf_text(self, file_path: Path) -> str:
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("pypdf is required for PDF document parsing") from exc

        reader = PdfReader(str(file_path))
        pages: list[str] = []
        for page in reader.pages:
            pages.append(page.extract_text() or "")
        return "\n".join(pages)

    def _extract_docx_text(self, file_path: Path) -> str:
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("python-docx is required for DOCX document parsing") from exc

        document = Document(str(file_path))
        return "\n".join(paragraph.text for paragraph in document.paragraphs if paragraph.text)
