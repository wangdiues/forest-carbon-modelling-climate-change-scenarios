"""Tests for runtime.py — RunContext creation and artifact tracking."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from forest_carbon.config import AppConfig
from forest_carbon.runtime import RunContext, create_run_context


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


def test_create_run_context_creates_output_directories(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    for directory in (ctx.run_dir, ctx.rasters_dir, ctx.maps_dir, ctx.tables_dir, ctx.figures_dir, ctx.models_dir):
        assert directory.exists(), f"Expected directory to exist: {directory}"


def test_create_run_context_git_hash_is_string(minimal_config: AppConfig) -> None:
    ctx = create_run_context(minimal_config)
    assert isinstance(ctx.git_hash, str)
    assert len(ctx.git_hash) > 0


# ---------------------------------------------------------------------------
# register_artifact
# ---------------------------------------------------------------------------


def test_register_artifact_stores_in_artifacts_dict(minimal_config: AppConfig, tmp_path: Path) -> None:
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


def test_register_artifact_is_retrievable_via_artifact_method(minimal_config: AppConfig, tmp_path: Path) -> None:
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
