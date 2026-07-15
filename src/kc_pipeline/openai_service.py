from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Any

from openai import OpenAI


KC_SCHEMA: dict[str, Any] = {
    "name": "knowledge_components",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "components": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "description": {"type": "string"},
                        "learning_objectives": {"type": "array", "items": {"type": "string"}},
                        "prerequisites": {"type": "array", "items": {"type": "string"}},
                        "keywords": {"type": "array", "items": {"type": "string"}},
                        "difficulty": {"type": "string", "enum": ["introductory", "intermediate", "advanced"]},
                        "page_numbers": {"type": "array", "items": {"type": "integer"}},
                    },
                    "required": ["title", "description", "learning_objectives", "prerequisites", "keywords", "difficulty", "page_numbers"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["components"],
        "additionalProperties": False,
    },
}


class OpenAIService:
    def __init__(self, llm_model: str | None = None, embedding_model: str | None = None) -> None:
        self.client = OpenAI()
        self.llm_model = llm_model or os.getenv("KC_LLM_MODEL", "gpt-4.1-mini")
        self.embedding_model = embedding_model or os.getenv("KC_EMBEDDING_MODEL", "text-embedding-3-small")

    def caption_image(self, image_path: Path, page_text: str) -> str:
        mime = "image/png" if image_path.suffix.lower() == ".png" else "image/jpeg"
        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        response = self.client.chat.completions.create(
            model=self.llm_model,
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": (
                        "Caption this document image in Vietnamese. Explain diagrams, charts, labels, "
                        "and educational meaning. Be factual and concise. Page context:\n" + page_text[:3000]
                    )},
                    {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{encoded}", "detail": "high"}},
                ],
            }],
            max_tokens=500,
        )
        return response.choices[0].message.content or ""

    def extract_kcs(self, markdown: str) -> list[dict[str, Any]]:
        response = self.client.chat.completions.create(
            model=self.llm_model,
            messages=[
                {"role": "system", "content": (
                    "You are an instructional knowledge analyst. Identify atomic, reusable knowledge components. "
                    "Every component must be grounded in the supplied page markers. Do not invent page numbers. "
                    "Write descriptions and metadata in Vietnamese. Merge duplicates across pages."
                )},
                {"role": "user", "content": markdown},
            ],
            response_format={"type": "json_schema", "json_schema": KC_SCHEMA},
        )
        content = response.choices[0].message.content
        if not content:
            raise RuntimeError("LLM returned no KC content")
        return json.loads(content)["components"]

    def embed(self, texts: list[str], batch_size: int = 100) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start:start + batch_size]
            response = self.client.embeddings.create(model=self.embedding_model, input=batch)
            vectors.extend(item.embedding for item in sorted(response.data, key=lambda item: item.index))
        return vectors

