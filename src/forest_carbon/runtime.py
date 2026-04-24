"""Run context — stable or versioned output directories and artifact tracking.

Runs can operate in either of two modes:

* ``version_outputs = True``:
  outputs are written under ``outputs/runs/<run_id>/`` and the latest
  successful snapshot is mirrored to ``outputs/``.
* ``version_outputs = False``:
  outputs are written directly into ``outputs/``. Existing contents are
  cleared at the start of the run so reruns replace old files in-place.

Every output artifact produced by a stage is registered in a
:class:`~forest_carbon.manifest.ManifestWriter` so that the complete
provenance of a run can be reconstructed from the CSV manifest.

Typical usage::

    from forest_carbon.runtime import create_run_context
    context = create_run_context(config)
    # ... run stages ...
    context.finalize()  # writes OUTPUT_MANIFEST.csv and run_metadata.json
"""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from .config import AppConfig
from .manifest import ManifestWriter


def effective_n_jobs(max_workers: int) -> int:
    """Return the effective ``n_jobs`` value for sklearn/joblib calls."""
    return max_workers if max_workers > 0 else -1


def _git_hash(repo_root: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=repo_root,
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        return "nogit"
    return result.stdout.strip() or "nogit"


def _clear_directory_contents(directory: Path) -> None:
    """Remove all children under *directory* while keeping the directory itself."""
    directory.mkdir(parents=True, exist_ok=True)
    for child in directory.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


@dataclass(slots=True)
class RunContext:
    """Execution context for a single pipeline run.

    Created by :func:`create_run_context` and passed to every pipeline stage.
    Stages write outputs to the sub-directories provided here and register
    each artifact via :meth:`register_artifact` for manifest tracking.

    Attributes
    ----------
    config:
        The application configuration active for this run.
    run_id:
        Unique identifier: ``<YYYYMMDDTHHMMSSz>_<git_hash>``.
    git_hash:
        Short SHA of the HEAD commit at run time, or ``"nogit"`` if no
        repository is found.
    started_at_utc:
        ISO-8601 UTC timestamp of when the run was created.
    run_dir:
        Root directory for all outputs of this run.
    rasters_dir / maps_dir / tables_dir / figures_dir / models_dir:
        Typed sub-directories for different artifact categories.
    manifest:
        Writer that accumulates artifact records and flushes them to CSV on
        :meth:`finalize`.
    artifacts:
        In-memory mapping of ``name → path`` for artifacts registered during
        this run.  Useful for downstream stages to locate outputs without
        re-reading the manifest CSV.
    """

    config: AppConfig
    run_id: str
    git_hash: str
    started_at_utc: str
    run_dir: Path
    rasters_dir: Path
    maps_dir: Path
    tables_dir: Path
    figures_dir: Path
    models_dir: Path
    manifest: ManifestWriter
    artifacts: dict[str, Path] = field(default_factory=dict)

    def register_artifact(
        self,
        *,
        name: str,
        path: Path,
        stage: str,
        artifact_type: str,
        units: str = "",
        description: str = "",
    ) -> Path:
        self.artifacts[name] = path
        self.manifest.add(
            stage=stage,
            artifact_name=name,
            artifact_type=artifact_type,
            path=path,
            units=units,
            description=description,
        )
        return path

    def artifact(self, name: str, default: Path | None = None) -> Path | None:
        return self.artifacts.get(name, default)

    def _write_provenance_markdown(self, metadata: Mapping[str, str | bool]) -> Path:
        artifact_rows = sorted(
            self.manifest.entries,
            key=lambda entry: (entry.stage, entry.artifact_type, entry.artifact_name),
        )
        lines = [
            "# Provenance",
            "",
            f"- Run ID: `{self.run_id}`",
            f"- Status: `{metadata['status']}`",
            f"- Git hash: `{self.git_hash}`",
            f"- Started at (UTC): `{self.started_at_utc}`",
            f"- Config path: `{self.config.config_path}`",
            f"- Manifest: `{metadata['manifest_path']}`",
            f"- Artifact count: `{len(artifact_rows)}`",
            "",
            "## Artifacts",
            "",
            "| Stage | Name | Type | Path | Description |",
            "| --- | --- | --- | --- | --- |",
        ]
        for entry in artifact_rows:
            desc = entry.description.replace("\n", " ").replace("|", "\\|")
            lines.append(
                f"| {entry.stage} | {entry.artifact_name} | {entry.artifact_type} | "
                f"`{entry.path}` | {desc} |"
            )

        provenance_path = self.run_dir / "PROVENANCE.md"
        provenance_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        return provenance_path

    def _sync_latest_snapshot(self) -> None:
        output_root = self.config.output_root
        if self.run_dir == output_root:
            return

        output_root.mkdir(parents=True, exist_ok=True)
        runs_root = self.config.runs_root.resolve()
        for child in output_root.iterdir():
            if child.resolve() == runs_root:
                continue
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()

        for child in self.run_dir.iterdir():
            destination = output_root / child.name
            if child.is_dir():
                shutil.copytree(child, destination)
            else:
                shutil.copy2(child, destination)

    def finalize(self, *, success: bool = True) -> None:
        manifest_path = self.manifest.write(write_latest=success)
        metadata = {
            "run_id": self.run_id,
            "git_hash": self.git_hash,
            "started_at_utc": self.started_at_utc,
            "manifest_path": str(manifest_path),
            "config_path": str(self.config.config_path),
            "status": "success" if success else "failed",
        }
        (self.run_dir / "run_metadata.json").write_text(
            json.dumps(metadata, indent=2),
            encoding="utf-8",
        )
        self._write_provenance_markdown(metadata)
        if success:
            self._sync_latest_snapshot()


def create_run_context(config: AppConfig) -> RunContext:
    git_hash = _git_hash(config.repo_root)
    started_at = datetime.now(UTC)
    if config.project.version_outputs:
        run_id = f"{started_at.strftime('%Y%m%dT%H%M%SZ')}_{git_hash}"
        run_dir = config.runs_root / run_id
    else:
        run_id = "latest"
        run_dir = config.output_root
        _clear_directory_contents(run_dir)

    rasters_dir = run_dir / "rasters"
    maps_dir = run_dir / "maps"
    tables_dir = run_dir / "tables"
    figures_dir = run_dir / "figures"
    models_dir = run_dir / "models"

    for directory in (run_dir, rasters_dir, maps_dir, tables_dir, figures_dir, models_dir):
        directory.mkdir(parents=True, exist_ok=True)

    manifest_path = run_dir / config.project.latest_manifest_name
    latest_manifest_path = (
        config.latest_manifest_path if config.project.write_latest_manifest else None
    )
    manifest = ManifestWriter(
        manifest_path=manifest_path,
        latest_manifest_path=latest_manifest_path,
        run_id=run_id,
        git_hash=git_hash,
    )
    return RunContext(
        config=config,
        run_id=run_id,
        git_hash=git_hash,
        started_at_utc=started_at.isoformat(),
        run_dir=run_dir,
        rasters_dir=rasters_dir,
        maps_dir=maps_dir,
        tables_dir=tables_dir,
        figures_dir=figures_dir,
        models_dir=models_dir,
        manifest=manifest,
    )
