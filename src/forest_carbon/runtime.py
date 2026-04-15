"""Run context — versioned output directories and artifact tracking.

Each pipeline run is assigned a unique ``run_id`` (UTC timestamp + short git
hash) which is used to namespace all output files under
``outputs/runs/<run_id>/``.  Every output artifact produced by a stage is
registered in a :class:`~forest_carbon.manifest.ManifestWriter` so that the
complete provenance of a run can be reconstructed from the CSV manifest.

Typical usage::

    from forest_carbon.runtime import create_run_context
    context = create_run_context(config)
    # ... run stages ...
    context.finalize()  # writes OUTPUT_MANIFEST.csv and run_metadata.json
"""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from .config import AppConfig
from .manifest import ManifestWriter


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

    def finalize(self) -> None:
        manifest_path = self.manifest.write()
        metadata = {
            "run_id": self.run_id,
            "git_hash": self.git_hash,
            "started_at_utc": self.started_at_utc,
            "manifest_path": str(manifest_path),
            "config_path": str(self.config.config_path),
        }
        (self.run_dir / "run_metadata.json").write_text(
            json.dumps(metadata, indent=2),
            encoding="utf-8",
        )


def create_run_context(config: AppConfig) -> RunContext:
    git_hash = _git_hash(config.repo_root)
    started_at = datetime.now(timezone.utc)
    run_id = f"{started_at.strftime('%Y%m%dT%H%M%SZ')}_{git_hash}"

    run_dir = config.runs_root / run_id if config.project.version_outputs else config.output_root
    rasters_dir = run_dir / "rasters"
    maps_dir = run_dir / "maps"
    tables_dir = run_dir / "tables"
    figures_dir = run_dir / "figures"
    models_dir = run_dir / "models"

    for directory in (run_dir, rasters_dir, maps_dir, tables_dir, figures_dir, models_dir):
        directory.mkdir(parents=True, exist_ok=True)

    manifest_path = run_dir / config.project.latest_manifest_name
    latest_manifest_path = config.latest_manifest_path if config.project.write_latest_manifest else None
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
