from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import yaml

logger = logging.getLogger(__name__)


def _normalize_text(text: str) -> str:
    return " ".join(text.replace("\r\n", "\n").replace("\r", "\n").split())


def _summarize(text: str, max_length: int = 320) -> str:
    text = _normalize_text(text)
    if len(text) <= max_length:
        return text
    return text[: max_length - 3].rstrip() + "..."


@dataclass(slots=True)
class DocumentEntry:
    id: str
    title: str
    path: Path
    source: str
    source_type: str
    tags: List[str] = field(default_factory=list)
    version: str = "1.0"
    updated_at: Optional[str] = None

    @classmethod
    def from_dict(cls, base_path: Path, data: Dict[str, Any]) -> "DocumentEntry":
        raw_path = Path(data["path"])
        if not raw_path.is_absolute():
            if raw_path.parts and raw_path.parts[0] == "data":
                path = raw_path.resolve()
            else:
                path = (base_path / raw_path).resolve()
        else:
            path = raw_path
        return cls(
            id=data["id"],
            title=data.get("title", data["id"]),
            path=path,
            source=data.get("source", "unknown"),
            source_type=data.get("source_type", "markdown"),
            tags=list(data.get("tags") or []),
            version=data.get("version", "1.0"),
            updated_at=data.get("updated_at"),
        )


class KnowledgeRepository:
    """Load and search internal knowledge documents."""

    def __init__(self, base_dir: Path | str = Path("data")) -> None:
        self.base_dir = Path(base_dir)
        self.index_path = self.base_dir / "index.json"
        self._entries: Dict[str, DocumentEntry] = {}
        self.refresh(force=True)

    # ------------------------------------------------------------------ #
    # Loading utilities
    # ------------------------------------------------------------------ #
    def refresh(self, force: bool = False) -> None:
        """Reload index.json if changed or if forced."""
        if not self.index_path.exists():
            logger.warning("Repository index not found at %s", self.index_path)
            self._entries.clear()
            return

        if not force and getattr(self, "_index_mtime", None) == self.index_path.stat().st_mtime:
            return

        with self.index_path.open("r", encoding="utf-8") as fp:
            raw_index = json.load(fp)

        entries: Dict[str, DocumentEntry] = {}
        for item in raw_index:
            try:
                entry = DocumentEntry.from_dict(self.base_dir, item)
                entries[entry.id] = entry
            except Exception as exc:  # pragma: no cover - defensive
                logger.exception("Failed to parse index entry %s: %s", item, exc)
        self._entries = entries
        self._index_mtime = self.index_path.stat().st_mtime
        logger.info("Loaded %d knowledge documents.", len(entries))

    def _load_entry(self, entry: DocumentEntry) -> Any:
        if not entry.path.exists():
            raise FileNotFoundError(entry.path)

        if entry.source_type in {"markdown", "md"}:
            return entry.path.read_text(encoding="utf-8")
        if entry.source_type == "json":
            return json.loads(entry.path.read_text(encoding="utf-8"))
        if entry.source_type in {"yaml", "yml"}:
            return yaml.safe_load(entry.path.read_text(encoding="utf-8"))
        return entry.path.read_text(encoding="utf-8")

    def list_entries(self, source: Optional[str] = None) -> Iterable[DocumentEntry]:
        self.refresh()
        for entry in self._entries.values():
            if source and entry.source != source:
                continue
            yield entry

    # ------------------------------------------------------------------ #
    # Policy & process search
    # ------------------------------------------------------------------ #
    def search_policies(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        return self._search_textual("policies", query, limit)

    def search_processes(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        return self._search_textual("processes", query, limit)

    def _search_textual(self, source: str, query: str, limit: int) -> List[Dict[str, Any]]:
        self.refresh()
        q = query.lower().strip()
        results: List[Dict[str, Any]] = []
        if not q:
            return results

        tokens = [token for token in q.split() if token]

        for entry in self.list_entries(source=source):
            try:
                content = self._load_entry(entry)
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning("Cannot load %s: %s", entry.path, exc)
                continue

            if isinstance(content, str):
                text = content.lower()
                score = 0
                if q in text:
                    score = len(tokens) or 1
                else:
                    score = sum(1 for token in tokens if token in text)
                if score:
                    results.append(
                        {
                            "id": entry.id,
                            "title": entry.title,
                            "summary": _summarize(content),
                            "path": str(entry.path),
                            "version": entry.version,
                            "updated_at": entry.updated_at,
                            "score": score,
                        }
                    )
            if len(results) >= limit:
                break
        return sorted(results, key=lambda item: item.get("score", 0), reverse=True)[:limit]

    # ------------------------------------------------------------------ #
    # HR directory helpers
    # ------------------------------------------------------------------ #
    def load_hr_directory(self) -> Dict[str, Any]:
        self.refresh()
        entry = next((e for e in self.list_entries(source="hr")), None)
        if not entry:
            return {}
        return self._load_entry(entry)

    def find_employee(self, name_keyword: str) -> List[Dict[str, Any]]:
        directory = self.load_hr_directory()
        employees = directory.get("employees", [])
        key = name_keyword.lower().strip()
        return [
            emp for emp in employees
            if key and key in emp.get("name", "").lower()
        ]

    def get_department(self, code: str) -> Optional[Dict[str, Any]]:
        directory = self.load_hr_directory()
        departments = directory.get("departments", [])
        normalized = code.strip().lower()
        for dept in departments:
            if dept.get("code", "").lower() == normalized:
                return dept
        return None


# Singleton-style accessor for convenience
repository = KnowledgeRepository()

