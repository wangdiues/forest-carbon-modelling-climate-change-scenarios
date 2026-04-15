# scripts/run_smoke_test.ps1
# Smoke test for the Python forest-carbon pipeline.
# Verifies package import, CLI availability, config loading, and output structure.

$ErrorActionPreference = "Stop"

Write-Host "--- Running Smoke Test ---"

# 1. Python package importable
python -c "import forest_carbon; print('[PASS] forest_carbon package imported')"
if ($LASTEXITCODE -ne 0) { Write-Error "[FAIL] forest_carbon package not importable"; exit 1 }

# 2. CLI responds
$help = python -m forest_carbon --help 2>&1
if ($LASTEXITCODE -ne 0) { Write-Error "[FAIL] forest-carbon CLI did not respond"; exit 1 }
Write-Host "[PASS] CLI responds to --help"

# 3. Config loads without error
python -c "
from forest_carbon.config import load_config
cfg = load_config('config/scenarios.yaml')
print(f'[PASS] Config loaded: project={cfg.project.name}')
"
if ($LASTEXITCODE -ne 0) { Write-Error "[FAIL] Config failed to load"; exit 1 }

# 4. Core source files present
$core_modules = @(
    "src/forest_carbon/pipeline_runner.py",
    "src/forest_carbon/config.py",
    "src/forest_carbon/manifest.py",
    "src/forest_carbon/raster_utils.py",
    "src/forest_carbon/pipelines/ensemble_agb.py",
    "src/forest_carbon/pipelines/carbon_stock.py",
    "src/forest_carbon/pipelines/uncertainty.py",
    "src/forest_carbon/pipelines/climate_projection.py"
)
foreach ($module in $core_modules) {
    if (Test-Path $module) {
        Write-Host "[PASS] Found $module"
    } else {
        Write-Error "[FAIL] Missing module: $module"
        exit 1
    }
}

# 5. Output directory structure
$output_dirs = @("outputs/maps", "outputs/rasters", "outputs/tables", "outputs/figures", "outputs/models")
foreach ($dir in $output_dirs) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
        Write-Host "[INFO] Created missing output directory: $dir"
    } else {
        Write-Host "[PASS] Output directory exists: $dir"
    }
}

# 6. Raw data directory safety check
if (Test-Path "data/rasters") {
    Write-Host "[PASS] Raw data directory located: data/rasters"
} else {
    Write-Host "[WARN] data/rasters not found — run download scripts before pipeline execution"
}

Write-Host "--- Smoke Test Passed ---"
exit 0
