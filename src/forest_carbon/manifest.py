"""Output manifest management — CSV-based artifact provenance tracking.

Every artifact produced by a pipeline run (rasters, tables, figures, models)
is recorded in a :class:`ManifestWriter` and flushed to a CSV file on
:meth:`~ManifestWriter.write`.  Two copies are written:

1. A run-specific manifest inside ``outputs/runs/<run_id>/OUTPUT_MANIFEST.csv``
   for reproducibility.
2. A "latest" copy at ``outputs/OUTPUT_MANIFEST.csv`` (optional) for
   convenient access without knowing the run ID.

Each row captures the run ID, UTC timestamp, git hash, stage name, artifact
name and type, file path, physical units, and a human-readable description.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd


@dataclass(slots=True)
class ManifestEntry:
    run_id: str
    created_at_utc: str
    git_hash: str
    stage: str
    artifact_name: str
    artifact_type: str
    path: str
    units: str
    description: str


class ManifestWriter:
    def __init__(
        self,
        manifest_path: Path,
        latest_manifest_path: Path | None,
        run_id: str,
        git_hash: str,
    ) -> None:
        self.manifest_path = manifest_path
        self.latest_manifest_path = latest_manifest_path
        self.run_id = run_id
        self.git_hash = git_hash
        self.entries: list[ManifestEntry] = []

    def add(
        self,
        *,
        stage: str,
        artifact_name: str,
        artifact_type: str,
        path: Path,
        units: str = "",
        description: str = "",
    ) -> None:
        entry = ManifestEntry(
            run_id=self.run_id,
            created_at_utc=datetime.now(UTC).isoformat(),
            git_hash=self.git_hash,
            stage=stage,
            artifact_name=artifact_name,
            artifact_type=artifact_type,
            path=str(path),
            units=units,
            description=description,
        )
        self.entries.append(entry)

    def write(self, *, write_latest: bool = True) -> Path:
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        rows = [dataclasses.asdict(entry) for entry in self.entries]
        frame = pd.DataFrame(rows)
        frame.to_csv(self.manifest_path, index=False)
        if write_latest and self.latest_manifest_path is not None:
            self.latest_manifest_path.parent.mkdir(parents=True, exist_ok=True)
            frame.to_csv(self.latest_manifest_path, index=False)
        return self.manifest_path
