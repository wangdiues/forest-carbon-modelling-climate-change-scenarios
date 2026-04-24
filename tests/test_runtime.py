"""Tests for runtime.py — RunContext creation and artifact tracking."""

from __future__ import annotations

import json
from dataclasses import replace as dc_replace
from pathlib import Path

from forest_carbon.config import AppConfig
from forest_carbon.runtime import RunContext, create_run_context, effective_n_jobs

# ---------------------------------------------------------------------------
# create_run_context
# ---------------------------------------------------------------------------


def test_create_run_context_returns_run_context(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    assert isinstance(ctx, RunContext)


def test_create_run_context_assigns_run_id(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    assert ctx.run_id
    assert "_" in ctx.run_id  # format: <timestamp>_<git_hash>


def test_create_run_context_nonversioned_uses_stable_output_root(minimal_config: AppConfig) -> None:
    stable = dc_replace(
        minimal_config,
        project=dc_replace(minimal_config.project, version_outputs=False),
    )
    stale = stable.output_root / "stale.txt"
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_text("old", encoding="utf-8")

    ctx = create_run_context(stable)

    assert ctx.run_id == "latest"
    assert ctx.run_dir == stable.output_root
    assert not stale.exists()


def test_create_run_context_creates_output_directories(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    for directory in (
        ctx.run_dir,
        ctx.rasters_dir,
        ctx.maps_dir,
        ctx.tables_dir,
        ctx.figures_dir,
        ctx.models_dir,
    ):
        assert directory.exists(), f"Expected directory to exist: {directory}"


def test_create_run_context_git_hash_is_string(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    assert isinstance(ctx.git_hash, str)
    assert len(ctx.git_hash) > 0


def test_effective_n_jobs_uses_auto_for_zero() -> None:
    assert effective_n_jobs(0) == -1
    assert effective_n_jobs(4) == 4


# ---------------------------------------------------------------------------
# register_artifact
# ---------------------------------------------------------------------------


def test_register_artifact_stores_in_artifacts_dict(
    minimal_config: AppConfig, tmp_path: Path
) -> None:
    ctx = create_run_context(minimal_config)
    path = tmp_path / "dummy.tif"
    path.write_bytes(b"")
    returned = ctx.register_artifact(
        name="test_artifact",
        path=path,
        stage="test_stage",
        artifact_type="raster",
        units="t/ha",
        description="A test artifact.",
    )
    assert ctx.artifacts["test_artifact"] == path
    assert returned == path


def test_register_artifact_is_retrievable_via_artifact_method(
    minimal_config: AppConfig, tmp_path: Path
) -> None:
    ctx = create_run_context(minimal_config)
    path = tmp_path / "art.tif"
    path.write_bytes(b"")
    ctx.register_artifact(name="myart", path=path, stage="s", artifact_type="raster")
    assert ctx.artifact("myart") == path


def test_artifact_returns_default_for_missing_key(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    assert ctx.artifact("nonexistent") is None
    default = Path("fallback")
    assert ctx.artifact("nonexistent", default) == default


# ---------------------------------------------------------------------------
# finalize
# ---------------------------------------------------------------------------


def test_finalize_writes_run_metadata_json(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    ctx.finalize()
    meta_path = ctx.run_dir / "run_metadata.json"
    assert meta_path.exists()
    metadata = json.loads(meta_path.read_text())
    assert metadata["run_id"] == ctx.run_id
    assert metadata["git_hash"] == ctx.git_hash


def test_finalize_mirrors_latest_snapshot_to_output_root(
    minimal_config: AppConfig, tmp_path: Path
) -> None:
    ctx = create_run_context(minimal_config)
    table_path = ctx.tables_dir / "dummy.csv"
    table_path.write_text("x\n1\n", encoding="utf-8")
    ctx.register_artifact(
        name="dummy_table",
        path=table_path,
        stage="test_stage",
        artifact_type="table",
        description="Dummy table for latest snapshot sync test.",
    )

    ctx.finalize()

    assert (minimal_config.output_root / "run_metadata.json").exists()
    assert (minimal_config.output_root / "OUTPUT_MANIFEST.csv").exists()
    assert (minimal_config.output_root / "PROVENANCE.md").exists()
    assert (minimal_config.output_root / "tables" / "dummy.csv").exists()


def test_finalize_failed_run_does_not_replace_latest_snapshot(
    minimal_config: AppConfig,
) -> None:
    existing = minimal_config.output_root / "run_metadata.json"
    existing.write_text('{"status":"previous"}', encoding="utf-8")

    ctx = create_run_context(minimal_config)
    ctx.finalize(success=False)

    assert existing.read_text(encoding="utf-8") == '{"status":"previous"}'
    assert (ctx.run_dir / "run_metadata.json").exists()
    assert (ctx.run_dir / "PROVENANCE.md").exists()
