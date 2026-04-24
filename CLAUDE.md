# Forest Carbon Modelling — Claude Code Project Instructions

## CRITICAL: All files stay inside this repository

Every session must keep **all** temporary files, caches, packages, and outputs
inside `E:/forest_carbon_modelling_climate_change_scenarios/`.
Never write to user-level or system-level directories.

---

## Python Environment

Always use the local virtual environment — never system Python:

```bash
# Run scripts
.venv/Scripts/python.exe script.py

# Install packages
.venv/Scripts/python.exe -m pip install <package>

# Run tests
.venv/Scripts/python.exe -m pytest tests/

# Run linter
.venv/Scripts/python.exe -m ruff check src/
```

The venv lives at `.venv/` inside this repo and is already configured.

---

## Environment Variables

Set these at the start of every shell session (or add to your shell profile
scoped to this directory):

```bash
export TMPDIR="$(pwd)/tmp"
export TEMP="$(pwd)/tmp"
export TMP="$(pwd)/tmp"
export PIP_CACHE_DIR="$(pwd)/.pip_cache"
export MPLCONFIGDIR="$(pwd)/.mpl_config"
export RUFF_CACHE_DIR="$(pwd)/.ruff_cache"
export MYPY_CACHE_DIR="$(pwd)/.mypy_cache"
export PYTEST_CACHE_DIR="$(pwd)/.pytest_cache"
```

A convenience script is provided at `scripts/activate_env.sh` (bash) and
`scripts/activate_env.bat` (Windows CMD).

---

## Directory Map

| Directory         | Purpose                                      |
|-------------------|----------------------------------------------|
| `.venv/`          | Python virtual environment (packages)        |
| `.pip_cache/`     | pip download cache (repo-local)              |
| `.mpl_config/`    | Matplotlib config & font cache               |
| `.ruff_cache/`    | Ruff lint cache                              |
| `.mypy_cache/`    | Mypy type-check cache                        |
| `.pytest_cache/`  | Pytest cache                                 |
| `tmp/`            | Temporary files (auto-cleaned, gitignored)   |
| `data/`           | Input data (rasters, shapefiles, tables)     |
| `outputs/`        | Pipeline outputs                             |
| `src/`            | Source code                                  |
| `tests/`          | Test suite                                   |
| `scripts/`        | Helper scripts                               |
| `config/`         | Configuration YAML files                     |

---

## Package Management

```bash
# Add a new dependency
.venv/Scripts/python.exe -m pip install <package>
# Then pin it:
.venv/Scripts/python.exe -m pip freeze > requirements_lock.txt

# Install from lock file (reproducible)
.venv/Scripts/python.exe -m pip install -r requirements_lock.txt \
    --cache-dir .pip_cache
```

---

## Never Do

- `pip install` without the venv prefix (installs to system)
- Write temp files outside `tmp/`
- Store credentials outside `credentials/` (already gitignored)
- Use absolute paths to user home in code (`C:/Users/DELL/...`)
