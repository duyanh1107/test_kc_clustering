from __future__ import annotations

import argparse
import os
from pathlib import Path

from dotenv import load_dotenv

from .clustering import cluster_kcs
from .io_utils import read_jsonl, write_json, write_jsonl
from .kc_extraction import build_kcs, embedding_text
from .openai_service import OpenAIService
from .pdf_to_markdown import convert_pdf
from .reporting import generate_report


def run(args: argparse.Namespace) -> Path:
    pdf = args.pdf.resolve()
    output_root = args.output.resolve()
    if not pdf.exists():
        raise FileNotFoundError(pdf)
    if not os.getenv("OPENAI_API_KEY") and not args.no_captions:
        raise RuntimeError("Set OPENAI_API_KEY, or pass --no-captions for the PDF-to-Markdown-only stage.")

    service = None if args.no_captions else OpenAIService(args.llm_model, args.embedding_model)
    captioner = service.caption_image if service else None
    markdown_path, pages_path = convert_pdf(pdf, output_root, captioner)
    print(f"[1/4] Markdown: {markdown_path}")
    if args.no_captions:
        print("Stopped after Markdown because --no-captions was supplied.")
        return markdown_path.parent

    doc_dir = markdown_path.parent
    kc_path = doc_dir / "knowledge_components.jsonl"
    kcs = build_kcs(markdown_path, pages_path, kc_path, service.extract_kcs)
    print(f"[2/4] Knowledge components: {len(kcs)} -> {kc_path}")

    texts = [embedding_text(kc) for kc in kcs]
    vectors = service.embed(texts, args.embedding_batch_size)
    embedding_rows = [
        {"kc_id": kc["kc_id"], "model": service.embedding_model, "embedding_text": text, "vector": vector}
        for kc, text, vector in zip(kcs, texts, vectors)
    ]
    embedding_path = doc_dir / "embeddings.jsonl"
    write_jsonl(embedding_path, embedding_rows)
    print(f"[3/4] Embeddings: {embedding_path}")

    result = cluster_kcs(kcs, vectors, args.k)
    cluster_path = doc_dir / "clusters.json"
    write_json(cluster_path, result)
    print(f"[4/4] Clusters (k={result['k']}): {cluster_path}")
    report_path = generate_report(kcs, result, doc_dir / "cluster_report.html")
    print(f"[report] Open in browser: {report_path}")
    return doc_dir


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Extract and cluster knowledge components from a PDF")
    parser.add_argument("pdf", type=Path)
    parser.add_argument("--output", type=Path, default=Path("artifacts"))
    parser.add_argument("--k", type=int, help="Number of clusters; auto-selected when omitted")
    parser.add_argument("--llm-model", default=None)
    parser.add_argument("--embedding-model", default=None)
    parser.add_argument("--embedding-batch-size", type=int, default=100)
    parser.add_argument("--no-captions", action="store_true", help="Local smoke test: extract Markdown/images only, without API calls")
    return parser


def main() -> None:
    load_dotenv()
    run(build_parser().parse_args())


if __name__ == "__main__":
    main()
