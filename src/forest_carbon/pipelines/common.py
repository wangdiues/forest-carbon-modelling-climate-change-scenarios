"""Common helpers for pipeline stages.

These utilities handle the two standard patterns for resolving input paths:

1. **state-or-config** — prefer a path stored in the shared pipeline state
   (produced by an earlier stage in the same run) and fall back to a
   configured file path on disk.

2. **first-existing** — walk an ordered list of (state_key, config_path)
   candidates and return the first one that is available, either in state or
   as an existing file.  Used for optional inputs such as ensemble vs.
   projected AGB.
"""

from __future__ import annotations

from pathlib import Path

from ..config import AppConfig


def state_or_config_path(
    state: dict[str, Path],
    state_key: str,
    config: AppConfig,
    config_path: str,
) -> Path:
    """Return a path from *state* if present, otherwise resolve *config_path*.

    Parameters
    ----------
    state:
        Shared pipeline state dictionary populated by preceding stages.
    state_key:
        Key to look up in *state*.
    config:
        Application configuration used for path resolution.
    config_path:
        Relative or absolute path string from the configuration file; used
        as fallback when *state_key* is absent.
    """
    if state_key in state:
        return state[state_key]
    return config.resolve_path(config_path)


def first_existing_path(
    state: dict[str, Path],
    candidates: list[tuple[str, str | None]],
    config: AppConfig,
) -> Path | None:
    """Return the first available path from an ordered list of candidates.

    Each candidate is a ``(state_key, config_path)`` pair.  The function first
    checks whether *state_key* is present in *state*; if not it resolves
    *config_path* and returns it when the file exists.  ``None`` is returned
    when no candidate is found.

    Parameters
    ----------
    state:
        Shared pipeline state dictionary.
    candidates:
        Ordered list of ``(state_key, config_path)`` pairs.  *config_path*
        may be ``None`` to skip the file-existence check for that entry.
    config:
        Application configuration used for path resolution.
    """
    for state_key, config_path in candidates:
        if state_key in state:
            return state[state_key]
        if config_path is None:
            continue
        resolved = config.resolve_path(config_path)
        if resolved.exists():
            return resolved
    return None
