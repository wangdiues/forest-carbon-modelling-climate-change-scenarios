# Forest Carbon Pipeline

This repository now includes a Python-first implementation of the Bhutan forest carbon workflow.

## Install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .[dev]
```

## Main Commands

```powershell
forest-carbon preflight --config config/scenarios.yaml
forest-carbon smoke --config config/scenarios.yaml
forest-carbon run --config config/scenarios.yaml
forest-carbon sanity --config config/scenarios.yaml
```

## Stage Commands

```powershell
forest-carbon run --config config/scenarios.yaml --stage agb_projection --stage bgb_estimation
forest-carbon gee export-agb-evi --config config/scenarios.yaml
forest-carbon gee export-npp --config config/scenarios.yaml
forest-carbon download-worldcover --config config/scenarios.yaml
```

## Notes

- The Python package writes versioned outputs under `outputs/runs/<timestamp>_<git-hash>/`.
- `config/scenarios.yaml` is now the canonical source of paths, constants, and column mappings.
- The original R and PowerShell scripts are left in place for reference, but the new CLI is intended to replace them.
