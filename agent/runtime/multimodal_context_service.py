from __future__ import annotations

from pathlib import Path

from agent.runtime.document_parser_service import DocumentParserService
from agent.runtime.image_analysis_service import ImageAnalysisService


class MultimodalContextService:
    def __init__(self, *, project_root: Path, llm_provider):
        self.document_parser = DocumentParserService(project_root=project_root)
        self.image_analysis_service = ImageAnalysisService(
            project_root=project_root,
            llm_provider=llm_provider,
        )

    async def build_context(self, *, attachments: list, user_message: str) -> dict:
        materials: list[dict] = []
        combined_sections: list[str] = []

        for attachment in attachments or []:
            attachment_type = (attachment.type or "").lower()
            if attachment_type == "document":
                parsed = await self.document_parser.parse_attachment(
                    attachment,
                    user_message=user_message,
                )
                materials.append(
                    {
                        "attachmentId": parsed.attachment_id,
                        "type": "document",
                        "name": parsed.name,
                        "title": parsed.title,
                        "summary": parsed.summary,
                        "selectedChunks": parsed.selected_chunks,
                        "qualityFlags": parsed.quality_flags,
                    }
                )
                combined_sections.append(f"[Document: {parsed.name}]\n{parsed.summary}")
                continue

            if attachment_type == "image":
                parsed_image = await self.image_analysis_service.analyze_attachment(
                    attachment,
                    user_message=user_message,
                )
                materials.append(
                    {
                        "attachmentId": parsed_image.attachment_id,
                        "type": "image",
                        "name": parsed_image.name,
                        "summary": parsed_image.summary,
                        "sceneDescription": parsed_image.scene_description,
                        "keyObjects": parsed_image.key_objects,
                        "eventClues": parsed_image.event_clues,
                        "uncertainties": parsed_image.uncertainties,
                        "newsAngles": parsed_image.news_angles,
                    }
                )
                combined_sections.append(
                    f"[Image: {parsed_image.name}]\n"
                    f"Summary: {parsed_image.summary}\n"
                    f"Scene: {parsed_image.scene_description}\n"
                    f"Objects: {', '.join(parsed_image.key_objects)}\n"
                    f"Clues: {', '.join(parsed_image.event_clues)}\n"
                    f"Uncertainties: {', '.join(parsed_image.uncertainties)}"
                )
                continue

            materials.append(
                {
                    "attachmentId": attachment.attachment_id,
                    "type": attachment_type,
                    "name": attachment.name,
                    "status": "ignored",
                    "reason": "unsupported_attachment_type",
                }
            )

        combined_summary = "\n\n".join(combined_sections).strip()
        return {
            "materials": materials,
            "combinedSummary": combined_summary,
        }
