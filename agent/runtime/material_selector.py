from __future__ import annotations

import re


class MaterialSelector:
    def __init__(self, *, max_chunks: int = 6, max_chunk_chars: int = 1200):
        self.max_chunks = max_chunks
        self.max_chunk_chars = max_chunk_chars

    def split_text(self, text: str) -> list[str]:
        normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n")
        blocks = [item.strip() for item in re.split(r"\n\s*\n+", normalized) if item.strip()]
        chunks: list[str] = []
        for block in blocks:
            if len(block) <= self.max_chunk_chars:
                chunks.append(block)
                continue

            start = 0
            while start < len(block):
                end = min(start + self.max_chunk_chars, len(block))
                chunks.append(block[start:end].strip())
                start = end

        return chunks

    def select_relevant_chunks(self, *, user_message: str, text: str) -> list[str]:
        chunks = self.split_text(text)
        if not chunks:
            return []

        keywords = self._extract_keywords(user_message)
        scored: list[tuple[int, int, str]] = []
        for index, chunk in enumerate(chunks):
            score = self._score_chunk(chunk, keywords)
            scored.append((score, -index, chunk))

        scored.sort(reverse=True)
        selected = [item[2] for item in scored[: self.max_chunks]]
        selected = [item for item in selected if item]
        if not selected:
            return chunks[: self.max_chunks]
        return selected

    def _extract_keywords(self, text: str) -> set[str]:
        raw_tokens = re.findall(r"[\u4e00-\u9fffA-Za-z0-9]{2,}", text or "")
        return {token.lower() for token in raw_tokens[:20]}

    def _score_chunk(self, chunk: str, keywords: set[str]) -> int:
        score = min(len(chunk), self.max_chunk_chars) // 80
        lower_chunk = chunk.lower()
        for keyword in keywords:
            if keyword and keyword in lower_chunk:
                score += 6
        if any(marker in chunk for marker in ("时间", "地点", "活动", "会议", "发布", "举行", "记者", "报道")):
            score += 3
        if len(chunk) < 40:
            score -= 2
        return score
