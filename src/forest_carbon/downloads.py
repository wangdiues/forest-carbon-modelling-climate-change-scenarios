"""Download helpers."""

from __future__ import annotations

import logging
import time
from pathlib import Path

import requests

from .config import AppConfig
from .constants import DEFAULT_WORLD_COVER_TILES

LOGGER = logging.getLogger(__name__)


def _download_with_retry(
    url: str,
    output_path: Path,
    *,
    max_retries: int = 3,
    timeout: int = 120,
) -> None:
    """Download *url* to *output_path* with exponential-backoff retry.

    Parameters
    ----------
    url:
        Remote URL to fetch.
    output_path:
        Destination file path (parent must exist).
    max_retries:
        Maximum number of attempts before re-raising the last exception.
    timeout:
        Per-request timeout in seconds.
    """
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(url, stream=True, timeout=timeout)
            response.raise_for_status()
            with output_path.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        handle.write(chunk)
            return
        except requests.RequestException as exc:
            if attempt == max_retries:
                raise
            wait = 2**attempt
            LOGGER.warning(
                "Download attempt %d/%d failed for %s: %s. Retrying in %ds.",
                attempt,
                max_retries,
                url,
                exc,
                wait,
            )
            time.sleep(wait)


def download_worldcover(
    config: AppConfig,
    *,
    tiles: tuple[str, ...] = DEFAULT_WORLD_COVER_TILES,
) -> list[Path]:
    output_dir = config.resolve_path("data/rasters/LandCover/ESA_WorldCover_2021")
    output_dir.mkdir(parents=True, exist_ok=True)
    base_url = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map"

    downloaded: list[Path] = []
    for tile in tiles:
        url = f"{base_url}/ESA_WorldCover_10m_2021_v200_{tile}_Map.tif"
        output_path = output_dir / f"{tile}_ESA_WorldCover_2021.tif"
        if output_path.exists():
            downloaded.append(output_path)
            continue
        LOGGER.info("Downloading WorldCover tile %s …", tile)
        _download_with_retry(url, output_path)
        downloaded.append(output_path)
    return downloaded
