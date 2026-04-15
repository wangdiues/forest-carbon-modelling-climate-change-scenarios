"""Command line interface."""

from __future__ import annotations

from pathlib import Path

import typer

from .checks import CheckReport, run_preflight, run_sanity, run_smoke
from .config import load_config
from .downloads import download_worldcover
from .gee_exports import start_agb_evi_exports, start_npp_exports
from .logging_utils import configure_logging
from .pipeline_runner import run_pipeline

app = typer.Typer(help="Forest carbon modeling CLI.")
gee_app = typer.Typer(help="Google Earth Engine export commands.")
app.add_typer(gee_app, name="gee")


def _print_report(report: CheckReport) -> None:
    for line in report.infos:
        typer.echo(line)
    for line in report.warnings:
        typer.echo(line)
    for line in report.errors:
        typer.echo(line)


def _load_config(config_path: Path):
    config = load_config(config_path)
    configure_logging(config.runtime.log_level)
    return config


@app.command()
def preflight(
    config: Path = typer.Option(Path("config/scenarios.yaml"), "--config"),
    stage: list[str] = typer.Option(None, "--stage"),
) -> None:
    loaded = _load_config(config)
    report = run_preflight(loaded, stage or None)
    _print_report(report)
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def smoke(config: Path = typer.Option(Path("config/scenarios.yaml"), "--config")) -> None:
    loaded = _load_config(config)
    report = run_smoke(loaded)
    _print_report(report)
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def sanity(
    config: Path = typer.Option(Path("config/scenarios.yaml"), "--config"),
    run_dir: Path | None = typer.Option(None, "--run-dir"),
) -> None:
    loaded = _load_config(config)
    report = run_sanity(loaded, run_dir=run_dir)
    _print_report(report)
    if not report.ok:
        raise typer.Exit(code=1)


@app.command()
def run(
    config: Path = typer.Option(Path("config/scenarios.yaml"), "--config"),
    stage: list[str] = typer.Option(None, "--stage"),
    skip_preflight: bool = typer.Option(False, "--skip-preflight"),
) -> None:
    loaded = _load_config(config)
    context = run_pipeline(loaded, stages=stage or None, skip_preflight=skip_preflight)
    typer.echo(f"Run completed: {context.run_dir}")
    typer.echo(f"Manifest: {context.run_dir / loaded.project.latest_manifest_name}")


@app.command("download-worldcover")
def download_worldcover_command(config: Path = typer.Option(Path("config/scenarios.yaml"), "--config")) -> None:
    loaded = _load_config(config)
    downloaded = download_worldcover(loaded)
    for path in downloaded:
        typer.echo(str(path))


@gee_app.command("export-agb-evi")
def export_agb_evi(config: Path = typer.Option(Path("config/scenarios.yaml"), "--config")) -> None:
    loaded = _load_config(config)
    tasks = start_agb_evi_exports(loaded)
    for task in tasks:
        typer.echo(f"{task['name']}: {task['task_id']}")


@gee_app.command("export-npp")
def export_npp(config: Path = typer.Option(Path("config/scenarios.yaml"), "--config")) -> None:
    loaded = _load_config(config)
    tasks = start_npp_exports(loaded)
    for task in tasks:
        typer.echo(f"{task['name']}: {task['task_id']}")


def main() -> None:
    app()
