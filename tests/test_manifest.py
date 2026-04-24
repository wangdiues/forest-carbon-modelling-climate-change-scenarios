"""Tests for manifest.py — ManifestWriter artifact tracking."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from forest_carbon.manifest import ManifestWriter


def _writer(tmp_path: Path, *, with_latest: bool = False) -> ManifestWriter:
    return ManifestWriter(
        manifest_path=tmp_path / "run" / "MANIFEST.csv",
        latest_manifest_path=tmp_path / "OUTPUT_MANIFEST.csv" if with_latest else None,
        run_id="20260101T000000Z_abc1234",
        git_hash="abc1234",
    )


def test_manifest_writer_write_creates_file(tmp_path: Path) -> None:
    writer = _writer(tmp_path)
    path = tmp_path / "artifact.tif"
    path.write_bytes(b"")
    writer.add(stage="agb_projection", artifact_name="agb_2024", artifact_type="raster", path=path)
    manifest_path = writer.write()
    assert manifest_path.exists()


def test_manifest_writer_entries_in_csv(tmp_path: Path) -> None:
    writer = _writer(tmp_path)
    path = tmp_path / "out.tif"
    path.write_bytes(b"")
    writer.add(
        stage="test_stage",
        artifact_name="my_raster",
        artifact_type="raster",
        path=path,
        units="t/ha",
    )
    writer.write()
    df = pd.read_csv(writer.manifest_path)
    assert len(df) == 1
    assert df["artifact_name"].iloc[0] == "my_raster"
    assert df["units"].iloc[0] == "t/ha"


def test_manifest_writer_copies_to_latest_path(tmp_path: Path) -> None:
    writer = _writer(tmp_path, with_latest=True)
    path = tmp_path / "out.tif"
    path.write_bytes(b"")
    writer.add(stage="s", artifact_name="a", artifact_type="raster", path=path)
    writer.write()
    assert writer.latest_manifest_path.exists()


def test_manifest_writer_run_id_in_every_row(tmp_path: Path) -> None:
    writer = _writer(tmp_path)
    for i in range(3):
        p = tmp_path / f"f{i}.tif"
        p.write_bytes(b"")
        writer.add(stage="s", artifact_name=f"art_{i}", artifact_type="raster", path=p)
    writer.write()
    df = pd.read_csv(writer.manifest_path)
    assert (df["run_id"] == "20260101T000000Z_abc1234").all()
