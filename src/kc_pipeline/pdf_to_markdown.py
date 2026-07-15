from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Callable

import fitz

from .io_utils import write_jsonl


Captioner = Callable[[Path, str], str]


def convert_pdf(pdf_path: Path, output_dir: Path, captioner: Captioner | None = None) -> tuple[Path, Path]:
    doc_dir = output_dir / pdf_path.stem
    image_dir = doc_dir / "images"
    image_dir.mkdir(parents=True, exist_ok=True)
    pages: list[dict] = []
    markdown_parts = [f"# {pdf_path.stem}\n"]

    with fitz.open(pdf_path) as document:
        for page_index, page in enumerate(document):
            page_number = page_index + 1
            text = page.get_text("text").strip()
            image_rows = []
            for image_index, image in enumerate(page.get_images(full=True), start=1):
                xref = image[0]
                raw = document.extract_image(xref)
                digest = hashlib.sha1(raw["image"]).hexdigest()[:10]
                # Normalize PDF-native formats (notably JPEG2000/JPX and CMYK)
                # because vision APIs commonly accept only PNG/JPEG/GIF/WebP.
                image_path = image_dir / f"p{page_number:04d}_img{image_index:02d}_{digest}.png"
                if not image_path.exists():
                    pixmap = fitz.Pixmap(document, xref)
                    if pixmap.colorspace and pixmap.colorspace.n > 3:
                        pixmap = fitz.Pixmap(fitz.csRGB, pixmap)
                    pixmap.save(image_path)
                caption = captioner(image_path, text) if captioner else "Image extracted; captioning disabled."
                image_rows.append({"path": image_path.relative_to(doc_dir).as_posix(), "caption": caption})

            section = [f"\n<!-- page: {page_number} -->\n", f"## Page {page_number}\n", text or "_[No extractable text]_", ""]
            for row in image_rows:
                section.extend([f"![{row['caption']}]({row['path']})", f"*Image caption: {row['caption']}*", ""])
            page_markdown = "\n".join(section)
            markdown_parts.append(page_markdown)
            pages.append({
                "page_number": page_number,
                "text": text,
                "images": image_rows,
                "markdown": page_markdown,
                "source_pdf": str(pdf_path),
            })

    markdown_path = doc_dir / "document.md"
    pages_path = doc_dir / "pages.jsonl"
    markdown_path.write_text("\n".join(markdown_parts), encoding="utf-8")
    write_jsonl(pages_path, pages)
    return markdown_path, pages_path
