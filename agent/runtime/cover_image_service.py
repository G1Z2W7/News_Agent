from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4


class CoverImageService:
    def __init__(self, *, project_root: Path, llm_provider):
        self.project_root = project_root
        self.llm_provider = llm_provider
        self.image_root = self.project_root / "uploads" / "images"
        self.public_base_url = self._load_public_base_url()

    async def generate_for_draft(self, *, draft: dict) -> dict:
        prompt_payload = await self.llm_provider.generate_cover_image_prompt(draft=draft)
        prompt = str(prompt_payload.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("cover image prompt is empty")

        generation = await self.llm_provider.generate_image(prompt=prompt, size="1024x1024")
        relative_url, full_url, filename = self._persist_generated_image(generation)
        return {
            "prompt": prompt,
            "style": prompt_payload.get("style"),
            "path": relative_url,
            "url": full_url,
            "filename": filename,
            "size": generation.get("size"),
        }

    def _persist_generated_image(self, generation: dict) -> tuple[str, str, str]:
        date_path = datetime.now().strftime("%Y%m%d")
        target_dir = self.image_root / "generated" / date_path
        target_dir.mkdir(parents=True, exist_ok=True)

        mime_type = str(generation.get("mime_type") or "image/png").lower()
        suffix = ".png" if "png" in mime_type else ".jpg"
        filename = f"{datetime.now().strftime('%H%M%S')}_{uuid4().hex}{suffix}"
        target_path = target_dir / filename

        b64_json = generation.get("b64_json")
        image_url = generation.get("url")
        if b64_json:
            target_path.write_bytes(base64.b64decode(b64_json))
        elif image_url:
            with urlopen(image_url, timeout=30) as response:
                target_path.write_bytes(response.read())
        else:
            raise ValueError("generated image payload missing image bytes")

        relative_url = f"/uploads/images/generated/{date_path}/{filename}".replace("\\", "/")
        if self.public_base_url:
            full_url = f"{self.public_base_url}{relative_url}"
        else:
            full_url = relative_url
        return relative_url, full_url, filename

    def _load_public_base_url(self) -> str:
        try:
            from utils.config_utils import APP_PUBLIC_BASE_URL

            return APP_PUBLIC_BASE_URL
        except Exception:
            return ""
