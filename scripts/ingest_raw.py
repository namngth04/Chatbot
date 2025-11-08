#!/usr/bin/env python
"""Convert raw documents (txt/json/docx/pdf) into processed knowledge base files.

Usage:
    python scripts/ingest_raw.py
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Dict, List, Tuple

from docx import Document

RAW_DIR = Path("data/raw")
OUTPUT_ROOT = Path("data")
PROCESSED_DIRS = {
    "policies": OUTPUT_ROOT / "policies",
    "processes": OUTPUT_ROOT / "processes",
    "hr": OUTPUT_ROOT / "hr",
}
INDEX_PATH = OUTPUT_ROOT / "index.json"


class ConversionError(RuntimeError):
    pass


def ensure_dirs() -> None:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    for path in PROCESSED_DIRS.values():
        if path.exists():
            shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)


def detect_category(file_path: Path) -> Tuple[str, str]:
    name = file_path.stem
    if name.startswith("policies_"):
        return "policies", "markdown"
    if name.startswith("process_"):
        return "processes", "markdown"
    if name.startswith("hr_"):
        return "hr", "json"
    raise ConversionError(f"Không xác định được category cho file {file_path.name}")


def extract_slug(file_path: Path) -> str:
    name = file_path.stem
    if "_" in name:
        return name.split("_", 1)[1]
    return name


def read_text(file_path: Path) -> str:
    text = file_path.read_text(encoding="utf-8-sig")
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    return text


def normalize_markdown(content: str) -> Tuple[str, str]:
    lines = [line.rstrip() for line in content.splitlines()]
    title = "Untitled"
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            title = stripped.lstrip("# ").strip() or title
            break
        # setext-style heading?
        if idx + 1 < len(lines):
            underline = lines[idx + 1].strip()
            if underline and set(underline) <= {"=", "-"}:
                title = stripped
                lines[idx] = f"# {title}"
                del lines[idx + 1]
                break
        title = stripped
        lines[idx] = f"# {title}"
        break
    return title, "\n".join(lines).strip() + "\n"


def process_txt(file_path: Path, dest_dir: Path) -> Dict[str, str]:
    content = read_text(file_path)
    title, markdown = normalize_markdown(content)
    slug = extract_slug(file_path)
    out_path = dest_dir / f"{slug}.md"
    out_path.write_text(markdown, encoding="utf-8")
    return {
        "id": f"{dest_dir.name}_{slug}",
        "title": title,
        "path": str(out_path.as_posix()),
        "source": dest_dir.name,
        "source_type": "markdown",
    }


def process_json(file_path: Path, dest_dir: Path) -> Dict[str, str]:
    data = json.loads(read_text(file_path))
    slug = extract_slug(file_path)
    out_path = dest_dir / f"{slug}.json"
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    title = slug.replace("_", " ").title()
    return {
        "id": f"{dest_dir.name}_{slug}",
        "title": title,
        "path": str(out_path.as_posix()),
        "source": dest_dir.name,
        "source_type": "json",
    }


def process_docx(file_path: Path, dest_dir: Path) -> Dict[str, str]:
    document = Document(file_path)
    parts: List[str] = []
    for block in document.paragraphs:
        text = block.text.strip()
        if text:
            parts.append(text)
    if not parts:
        raise ConversionError(f"Tệp DOCX trống: {file_path.name}")
    content = "\n".join(parts)
    title, markdown = normalize_markdown(content)
    slug = extract_slug(file_path)
    out_path = dest_dir / f"{slug}.md"
    out_path.write_text(markdown, encoding="utf-8")
    return {
        "id": f"{dest_dir.name}_{slug}",
        "title": title,
        "path": str(out_path.as_posix()),
        "source": dest_dir.name,
        "source_type": "markdown",
    }


def build_index(entries: List[Dict[str, str]]) -> None:
    timestamp = datetime.now(UTC).isoformat(timespec="seconds")
    for entry in entries:
        entry["updated_at"] = timestamp
        entry.setdefault("tags", [])
        entry.setdefault("version", "1.0")
    INDEX_PATH.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")


def run_ingest() -> None:
    if not RAW_DIR.exists():
        raise ConversionError("Thư mục data/raw không tồn tại.")

    ensure_dirs()
    index_entries: List[Dict[str, str]] = []

    for raw_file in RAW_DIR.iterdir():
        if raw_file.name.startswith('.') or raw_file.is_dir():
            continue
        category, target_type = detect_category(raw_file)
        dest_dir = PROCESSED_DIRS[category]
        if raw_file.suffix.lower() in {".txt", ".md"}:
            entry = process_txt(raw_file, dest_dir)
        elif raw_file.suffix.lower() == ".docx":
            entry = process_docx(raw_file, dest_dir)
        elif raw_file.suffix.lower() == ".json" and target_type == "json":
            entry = process_json(raw_file, dest_dir)
        else:
            raise ConversionError(f"Chưa hỗ trợ định dạng {raw_file.suffix} cho {raw_file.name}")
        index_entries.append(entry)
        print(f"[INGEST] {raw_file.name} -> {entry['path']}")

    build_index(index_entries)
    print(f"[INDEX] {INDEX_PATH}")


if __name__ == "__main__":
    run_ingest()
