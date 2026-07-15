from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any, Callable

from .io_utils import read_jsonl, write_jsonl


def _id(title: str) -> str:
    return "kc_" + hashlib.sha1(title.strip().lower().encode("utf-8")).hexdigest()[:12]


def build_kcs(markdown_path: Path, pages_path: Path, output_path: Path,
              extractor: Callable[[str], list[dict[str, Any]]]) -> list[dict[str, Any]]:
    markdown = markdown_path.read_text(encoding="utf-8")
    pages = {row["page_number"]: row for row in read_jsonl(pages_path)}
    components = extractor(markdown)
    enriched = []
    for component in components:
        page_numbers = sorted({p for p in component["page_numbers"] if p in pages})
        chunks = [{
            "page_number": p,
            "text": pages[p]["text"],
            "images": pages[p]["images"],
        } for p in page_numbers]
        enriched.append({"kc_id": _id(component["title"]), **component, "page_numbers": page_numbers, "chunks": chunks})
    write_jsonl(output_path, enriched)
    return enriched


def embedding_text(kc: dict[str, Any]) -> str:
    metadata = (
        f"Title: {kc['title']}\nDescription: {kc['description']}\n"
        f"Learning objectives: {'; '.join(kc['learning_objectives'])}\n"
        f"Prerequisites: {'; '.join(kc['prerequisites'])}\n"
        f"Keywords: {', '.join(kc['keywords'])}\nDifficulty: {kc['difficulty']}"
    )
    chunks = "\n\n".join(
        f"[Page {chunk['page_number']}]\n{chunk['text']}\n" +
        "\n".join(img["caption"] for img in chunk["images"])
        for chunk in kc["chunks"]
    )
    return metadata + "\n\nEvidence:\n" + chunks

