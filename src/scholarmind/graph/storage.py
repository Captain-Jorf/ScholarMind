from __future__ import annotations

import json
from pathlib import Path

from scholarmind.graph.schemas import PaperGraph

def _default_graph_dir() -> Path:
    try:
        from scholarmind.config import get_settings

        return get_settings().data_dir / "graphs"
    except Exception:
        return Path("data") / "graphs"


_DEFAULT_GRAPH_DIR = _default_graph_dir()


def _sanitize_filename(paper_id: str) -> str:
    sanitized = paper_id.strip()
    for char in ("/", "\\", ":", "*", "?", '"', "<", ">", "|"):
        sanitized = sanitized.replace(char, "_")
    return sanitized


class GraphStorage:
    def __init__(self, storage_dir: Path | None = None) -> None:
        self._storage_dir = storage_dir or _DEFAULT_GRAPH_DIR
        self._storage_dir.mkdir(parents=True, exist_ok=True)

    @property
    def storage_dir(self) -> Path:
        return self._storage_dir

    def _graph_path(self, paper_id: str) -> Path:
        filename = _sanitize_filename(paper_id)
        return self._storage_dir / f"{filename}.json"

    def save(self, graph: PaperGraph) -> Path:
        path = self._graph_path(graph.paper_id)
        data = graph.model_dump(mode="json")
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def load(self, paper_id: str) -> PaperGraph | None:
        path = self._graph_path(paper_id)
        if not path.exists():
            return None
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
        return PaperGraph.model_validate(data)

    def exists(self, paper_id: str) -> bool:
        return self._graph_path(paper_id).exists()

    def delete(self, paper_id: str) -> bool:
        path = self._graph_path(paper_id)
        if not path.exists():
            return False
        path.unlink()
        return True

    def list_paper_ids(self) -> list[str]:
        if not self._storage_dir.exists():
            return []
        return sorted(
            path.stem
            for path in self._storage_dir.glob("*.json")
            if path.is_file()
        )
