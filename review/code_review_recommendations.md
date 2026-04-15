# Code Review — Forest Carbon Modeling Workflow

**Date:** 2026-04-11
**Overall Rating:** 8/10 ⭐⭐⭐⭐
**Reviewer:** Qwen Code

---

## Executive Summary

This is a **well-designed, scientifically sound** codebase with excellent documentation, clean Python package structure, and solid test infrastructure. The main concerns fall into four categories:

1. **Error handling gaps** that could cause silent data loss on pipeline failure
2. **Scientific methodology deviation** (non-spatial cross-validation vs. specified spatial block CV)
3. **Redundant computations** that waste CPU and I/O resources
4. **Missing pipeline stages** critical to answering the stated research questions

With the critical and high-priority fixes applied, this will be a **best-practice reference** for environmental modeling workflows.

---

## Priority Legend

| Level | Action |
|-------|--------|
| 🔴 **CRITICAL** | Fix immediately — risks data loss, hangs, or incorrect results |
| 🟡 **HIGH** | Fix soon — correctness, performance, or maintainability issues |
| 🟢 **MEDIUM** | Plan to fix — improvements to robustness and user experience |
| 🔵 **LOW** | Nice to have — code quality and polish |

---

## 🔴 CRITICAL Issues

### 1. Pipeline Runner Has No Error Handling — Data Loss Risk

**Files:** `src/forest_carbon/pipeline_runner.py` (lines ~75-85)

**Current code:**
```python
context = create_run_context(config)
state: dict[str, Path] = {}
for stage in selected_stages:
    STAGE_FUNCTIONS[stage](config, context, state)
context.finalize()
return context
```

**Problem:** If any stage raises an exception (out-of-memory, missing data, numerical error), `context.finalize()` is **never called**. This means:
- No `OUTPUT_MANIFEST.csv` is written — provenance is lost
- No `run_metadata.json` is created — cannot reconstruct the run
- Partial outputs are left on disk with no record of what succeeded or failed
- User has no idea which stages completed or why the run stopped

**Recommended fix:**
```python
context = create_run_context(config)
state: dict[str, Path] = {}
try:
    for stage in selected_stages:
        try:
            LOGGER.info("Starting stage: %s", stage)
            STAGE_FUNCTIONS[stage](config, context, state)
            LOGGER.info("Completed stage: %s", stage)
        except Exception as e:
            LOGGER.error("Stage %s failed: %s", stage, e)
            context.finalize()  # Write partial manifest
            raise
    context.finalize()
except Exception:
    context.finalize()  # Ensure manifest is written even on unexpected errors
    raise
return context
```

**Impact:** Prevents silent data loss and enables debugging of failed runs.

---

### 2. GEE Authentication Will Hang in Automated Environments

**Files:** `src/forest_carbon/gee_exports.py` (lines 9-14)

**Current code:**
```python
def _initialize_earth_engine():
    import ee
    try:
        ee.Initialize()
    except Exception:
        ee.Authenticate()  # INTERACTIVE — requires browser input!
        ee.Initialize()
    return ee
```

**Problem:** `ee.Authenticate()` opens a browser and requires the user to paste an authorization code. In CI/CD pipelines, scheduled jobs, Docker containers, or server deployments, this will **hang indefinitely** with no useful error message.

**Recommended fix:**
```python
def _initialize_earth_engine():
    import ee
    try:
        ee.Initialize()
    except Exception as e:
        raise RuntimeError(
            "Earth Engine initialization failed. "
            "Run 'earthengine authenticate' manually first, or set credentials via "
            "environment variables. Error: %s" % e
        ) from e
    return ee
```

**Impact:** Prevents unexplained hangs in automated workflows.

---

### 3. Hardcoded Date Ranges in GEE Exports Ignore Config

**Files:** `src/forest_carbon/gee_exports.py` (lines 32-33, 76-77)

**Current code:**
```python
.filterDate("2014-01-01", "2020-12-31")   # hardcoded
.filterDate("2014-01-01", "2020-12-31")
# NPP loop:
for year in range(2014, 2025):  # hardcoded
```

**Problem:** The config file (`scenarios.yaml`) defines `science.base_year`, `science.projection_base_year`, and `science.target_year`, but these values are **completely ignored** by the GEE export functions. Changing the config to study a different time period will not update the exports.

**Recommended fix:**
```python
# AGB/EVI exports:
.filterDate(
    f"{config.science.base_year}-01-01",
    f"{config.science.projection_base_year}-12-31"
)

# NPP exports:
for year in range(
    config.science.base_year,
    config.science.target_year + 1
):
```

**Impact:** Ensures config changes propagate to all pipeline stages.

---

### 4. Carbon Stock Stage Recomputes BGB 2024 (Redundant + Risk of Inconsistency)

**Files:** `src/forest_carbon/pipelines/carbon_stock.py` (lines 89-96)

**Current code:**
```python
ratio = _ratio_raster(config, agb_2024, stage=stage)
bgb_2024 = (agb_2024.data[0] * ratio).astype("float32")
```

**Problem:**
- The `bgb_estimation` stage already computes `bgb_2024` and stores it in state
- `carbon_stock` **recomputes it from scratch** by re-rasterizing the forest type shapefile
- This is wasteful (expensive I/O repeated) and risky: if the two computations diverge (e.g., floating-point order differences), you get **inconsistent BGB values** between the BGB and carbon stages

**Recommended fix:** Use the BGB already computed by the `bgb_estimation` stage:
```python
from .common import state_or_config_path

bgb_2024_raster = align_raster_to_reference(
    state_or_config_path(state, "bgb_2024", config, config.rasters.bgb_2024),
    agb_2024,
)
bgb_2024 = bgb_2024_raster.data[0]
```

**Impact:** Eliminates redundant computation and ensures BGB consistency across stages.

---

### 5. Config Silently Drops Unknown YAML Keys (Typos Go Undetected)

**Files:** `src/forest_carbon/config.py` — `_replace_fields` function

**Current code:**
```python
def _replace_fields(instance: Any, values: dict[str, Any] | None) -> Any:
    if not values:
        return instance
    valid_keys = {key: value for key, value in values.items() if hasattr(instance, key)}
    return replace(instance, **valid_keys)
```

**Problem:** Typos in the YAML config are **silently ignored**. For example:
```yaml
science:
  carbon_frction: 0.47  # TYPO — key name is wrong
```
The config loads successfully with the default `0.47`, and the user has **zero indication** that their typo was ignored. This can lead to hours of debugging.

**Recommended fix:**
```python
def _replace_fields(
    instance: Any,
    values: dict[str, Any] | None,
    label: str = "",
) -> Any:
    if not values:
        return instance
    unknown = {k for k in values if not hasattr(instance, k)}
    if unknown:
        import warnings
        warnings.warn(
            f"Unknown configuration keys in '{label}': {unknown}. "
            f"These will be ignored."
        )
    valid_keys = {key: value for key, value in values.items() if hasattr(instance, key)}
    return replace(instance, **valid_keys)
```

Also update call sites in `load_config`:
```python
project=_replace_fields(ProjectSettings(), raw_data.get("project"), "project"),
science=_replace_fields(ScienceSettings(), raw_data.get("science"), "science"),
# ... etc.
```

**Impact:** Catches configuration typos immediately instead of silently using defaults.

---

## 🟡 HIGH-PRIORITY Issues

### 6. `_ratio_raster` Reads and Rasterizes Shapefile Every Time

**Files:** `src/forest_carbon/pipelines/bgb_estimation.py` (function `_ratio_raster`)

**Problem:** `_ratio_raster` is called by:
- `bgb_estimation.run()` — to compute BGB for 2014, 2020, 2024 (called once, ratio reused internally)
- `carbon_stock.run()` — **again** to recompute BGB 2024 (see Critical #4)

Each call:
1. Reads the forest type shapefile from disk via `gpd.read_file`
2. Maps forest types to R/S ratios
3. Rasterizes the vector to the AGB grid

For a large national shapefile, this is **expensive I/O and CPU repeated unnecessarily**.

**Recommended fix:**
- Compute the ratio raster once in `bgb_estimation`
- Store it as an artifact and read from state in `carbon_stock`
- Or cache it in a module-level variable

```python
# In bgb_estimation.py, add to state:
context.register_artifact(
    name="rs_ratio_raster",
    path=ratio_raster_path,
    stage=stage,
    artifact_type="raster",
    description="Root-to-shoot ratio raster.",
)
state["rs_ratio_raster"] = ratio_raster_path
```

**Impact:** Reduces redundant I/O and ensures ratio raster consistency.

---

### 7. Manifest Uses `entry.__dict__` — Will Fail with `slots=True`

**Files:** `src/forest_carbon/manifest.py` (line 73)

**Current code:**
```python
rows = [entry.__dict__ for entry in self.entries]
```

**Problem:** The `ManifestEntry` dataclass uses `@dataclass(slots=True)`. Dataclasses with `slots=True` **do not have a `__dict__` attribute**. Accessing `entry.__dict__` will raise `AttributeError` at runtime when the manifest is written.

**Recommended fix:**
```python
from dataclasses import asdict

rows = [asdict(entry) for entry in self.entries]
```

**Impact:** Prevents runtime crash when writing the output manifest.

---

### 8. No Retry Logic for WorldCover Downloads

**Files:** `src/forest_carbon/downloads.py`

**Current code:**
```python
response = requests.get(url, stream=True, timeout=120)
response.raise_for_status()
```

**Problem:** A single network timeout, 503 error, or transient failure causes the entire download to fail. For ESA WorldCover tiles (potentially 4 tiles × 500MB each), this means re-downloading everything from scratch with no resume capability.

**Recommended fix:** Add retry logic. Either use the `tenacity` library or implement manually:

```python
import time
import requests

def _download_with_retry(url: str, output_path: Path, *, max_retries: int = 3) -> None:
    for attempt in range(1, max_retries + 1):
        try:
            response = requests.get(url, stream=True, timeout=120)
            response.raise_for_status()
            with output_path.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=1024 * 1024):
                    if chunk:
                        handle.write(chunk)
            return  # Success
        except requests.RequestException as e:
            if attempt == max_retries:
                raise
            wait_seconds = 2 ** attempt
            time.sleep(wait_seconds)
```

Also add partial file detection:
```python
if output_path.exists():
    # Check if file is complete (e.g., by comparing size to Content-Length header)
    downloaded.append(output_path)
    continue
```

**Impact:** Prevents wasted bandwidth and time on transient network failures.

---

### 9. NPP Stage Loads Entire 11-Year Stack Into Memory Before Chunking

**Files:** `src/forest_carbon/pipelines/npp_trends.py` (lines 89-95)

**Current code:**
```python
stack = np.stack(
    [
        (reference if index == 0 else align_raster_to_reference(path, reference)).data[0]
        for index, path in enumerate(expected_paths)
    ],
    axis=0,
)

flat_stack = stack.reshape(len(DEFAULT_NPP_YEARS), -1).T
# ... then processes in chunks
```

**Problem:** For 500m resolution over Bhutan (~4000 × 3000 pixels), 11 years of float32 rasters:
- 11 × 4000 × 3000 × 4 bytes ≈ **528 MB** for the stack alone
- Plus aligned copies during reprojection
- Plus the chunking buffers

While the chunking helps with **processing**, the **entire stack is loaded into memory first**, defeating the purpose of chunking.

**Recommended fix:** Use memory-mapped arrays or process year-by-year:

```python
import numpy as np

# Create a memory-mapped file for the flat stack
flat_stack = np.memmap(
    context.run_dir / "npp_stack.dat",
    dtype="float32",
    mode="w+",
    shape=(reference.height * reference.width, len(DEFAULT_NPP_YEARS)),
)

for i, path in enumerate(expected_paths):
    raster = reference if i == 0 else align_raster_to_reference(path, reference)
    flat_stack[:, i] = raster.data[0].ravel()
    del raster  # Free memory

# Now process in chunks from the memory-mapped file
for start in range(0, flat_stack.shape[0], chunk_size):
    chunk = flat_stack[start:start + chunk_size]
    # ...
```

**Impact:** Enables processing of larger datasets without OOM errors.

---

### 10. Ensemble AGB Uses Non-Spatial Cross-Validation (Scientific Methodology Violation)

**Files:** `src/forest_carbon/pipelines/ensemble_agb.py` (lines 108-112)

**Current code:**
```python
splitter = KFold(
    n_splits=config.modeling.cv_folds,
    shuffle=True,
    random_state=config.modeling.random_seed,
)
```

**Problem:** The concept document (`COMPREHENSIVE_CONCEPT.md`, Section 6.1) explicitly specifies:

> **Primary: Spatial Block Cross-Validation**
> Use `blockCV`-style spatially separated folds to avoid inflated accuracy from spatial autocorrelation.

However, the implementation uses standard `KFold` with random shuffle. Nearby GEDI footprints will frequently end up in both train and test folds, giving **overoptimistic R² scores** that don't reflect true out-of-sample performance.

**Recommended fix:** Use `GroupKFold` with spatial blocking:

```python
from sklearn.model_selection import GroupKFold

# Assign each GEDI point to a spatial block (e.g., 0.5° grid cells)
training["spatial_block"] = (
    (training["lon"] * 2).astype(int).astype(str) + "_" +
    (training["lat"] * 2).astype(int).astype(str)
)

splitter = GroupKFold(n_splits=config.modeling.cv_folds)
for train_index, test_index in splitter.split(x_data, y_data, groups=training["spatial_block"]):
    model = RandomForestRegressor(...)
    model.fit(x_data.iloc[train_index], y_data.iloc[train_index])
    predictions = model.predict(x_data.iloc[test_index])
    # ...
```

Alternatively, install `scikit-learn` extension `spatialcv` or implement manual spatial blocking.

**Impact:** Produces scientifically defensible validation metrics. Without this, reported R² values are likely inflated by 5-15%.

---

## 🟢 MEDIUM-PRIORITY Issues

### 11. Metrics Functions Call `_valid_pairs` Redundantly

**Files:** `src/forest_carbon/metrics.py`

**Problem:** `summarise_predictions` calls `_valid_pairs(observed, predicted)` once, then passes the clean arrays to `rmse`, `mae`, `mbe`, and `correlation_r_squared` — each of which **calls `_valid_pairs` again** on already-clean data. While the arrays are already clean (so it's a no-op), this is:
- Wasteful (4 redundant passes over the data)
- Confusing to readers of the code
- Inconsistent with the docstring which says "non-finite pairs are excluded"

**Recommended fix:** Add internal variants that assume clean input:

```python
def _rmse_clean(observed: np.ndarray, predicted: np.ndarray) -> float:
    """RMSE on already-clean arrays (no NaN/Inf filtering)."""
    return float(np.sqrt(mean_squared_error(observed, predicted)))

def summarise_predictions(observed: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    clean_observed, clean_predicted = _valid_pairs(observed, predicted)
    return {
        "n": float(clean_observed.size),
        "r2": coefficient_of_determination(clean_observed, clean_predicted),
        "corr_r2": correlation_r_squared(clean_observed, clean_predicted),
        "rmse": _rmse_clean(clean_observed, clean_predicted),
        "mae": _mae_clean(clean_observed, clean_predicted),
        "mbe": _mbe_clean(clean_observed, clean_predicted),
    }
```

**Impact:** Minor performance improvement and clearer code intent.

---

### 12. Scatter Plot Axis Limits Can Cut Off Data Points

**Files:** `src/forest_carbon/plots.py` (lines 114-120)

**Current code:**
```python
lower = float(min(clean[x_column].min(), clean[y_column].min()))
upper = float(max(clean[x_column].max(), clean[y_column].max()))
axis.plot([lower, upper], [lower, upper], linestyle="--", color="red", linewidth=1)
# ...
axis.set_xlim(lower, upper)
axis.set_ylim(lower, upper)
```

**Problem:** When observed and predicted ranges differ significantly, the 1:1 line can extend well beyond the data region. Setting `xlim` and `ylim` to the same `[lower, upper]` forces a square plot that may:
- Cut off data points at the edges (no padding)
- Compress the 1:1 line into an unreadable corner if ranges are very different

**Recommended fix:**
```python
range_val = upper - lower
padding = max(range_val * 0.05, 1.0)  # 5% padding, minimum 1 unit
axis.set_xlim(lower - padding, upper + padding)
axis.set_ylim(lower - padding, upper + padding)
```

**Impact:** Prevents data points from being clipped at plot edges.

---

### 13. `pixel_area_hectares` Has No CRS Validation

**Files:** `src/forest_carbon/raster_utils.py` (lines 218-227)

**Problem:** If the raster CRS is geographic (degrees, e.g., EPSG:4326), `transform.a * transform.e` computes **degree-hectares**, not true hectares. The docstring mentions this, but the function does not **warn** the user. A user could unknowingly compute incorrect national carbon totals.

**Recommended fix:**
```python
def pixel_area_hectares(profile: dict[str, Any]) -> float:
    transform = profile["transform"]
    crs = profile.get("crs")
    if crs is not None and crs.is_geographic:
        import warnings
        warnings.warn(
            "CRS is geographic (%s). pixel_area_hectares returns degree-hectares, "
            "not true hectares. Reproject to a local equal-area CRS (e.g., UTM) "
            "for accurate area calculations." % crs
        )
    return abs(transform.a * transform.e) / 10_000.0
```

**Impact:** Prevents silently incorrect carbon stock calculations from geographic CRS.

---

### 14. No Empty-Data Checks in Multiple Pipeline Stages

**Files:**
- `src/forest_carbon/pipelines/ensemble_agb.py`
- `src/forest_carbon/pipelines/validation.py`

**Problem:** `agb_projection.py` correctly checks for empty data:
```python
if not np.any(valid_mask):
    raise ValueError("No overlapping valid pixels found for AGB projection.")
```

But **similar checks are missing** in:
- `ensemble_agb.run()` — What if no GEDI points fall within the raster extent after filtering?
- `validation.run()` — What if NFI plots don't overlap with predicted rasters?

Both would produce empty arrays that propagate through the pipeline, potentially writing NaN-filled rasters or crashing with cryptic errors.

**Recommended fix:**
```python
# In ensemble_agb.py, after sample_rasters:
if training.empty():
    raise ValueError(
        "No GEDI training points fall within the predictor raster extents. "
        "Check coordinate CRS and raster extents."
    )

# In validation.py, after sampling:
if validation.empty():
    raise ValueError(
        "No NFI plots overlap with the predicted AGB/BGB rasters. "
        "Check coordinate CRS and raster extents."
    )
```

**Impact:** Provides clear error messages instead of cryptic NaN propagation.

---

### 15. Smoke Test Script References Legacy R Scripts

**Files:** `scripts/run_smoke_test.ps1`

**Current code:**
```powershell
$core_scripts = @(
    "scripts/R_01_AGB_Projection.R",
    "scripts/R_02_BGB_Estimation.R",
    "scripts/R_04_Carbon_Stock_and_Change.R"
)
```

**Problem:** The smoke test checks for **legacy R scripts** that the Python implementation is intended to replace. The README states:

> "The original R and PowerShell scripts are left in place for reference, but the new CLI is intended to replace them."

The smoke test should verify the **Python pipeline** works, not the legacy scripts.

**Recommended fix:** Replace with Python-based checks:
```powershell
# Check that Python package is installed
python -c "import forest_carbon; print('[PASS] forest_carbon imported')" || exit 1

# Check that CLI works
forest-carbon --help | Select-String "forest-carbon" && Write-Host "[PASS] CLI responds"

# Check that config loads
forest-carbon preflight --config config/scenarios.yaml 2>&1 | Select-String "Config loaded"
```

Or remove this script entirely in favor of `forest-carbon smoke` and `forest-carbon preflight`.

**Impact:** Ensures smoke tests verify the current implementation, not legacy code.

---

## 🔵 LOW-PRIORITY / CODE QUALITY Issues

### 16. Stage Execution Order Is Not Validated Against Dependencies

**Files:** `src/forest_carbon/pipeline_runner.py`

**Problem:** Users can request `--stage validation` without running prerequisite stages. While preflight catches missing files, there's no **dependency graph validation** to warn about logical ordering errors.

**Recommendation:** Define stage dependencies and validate:
```python
STAGE_DEPENDENCIES = {
    "agb_projection": [],
    "bgb_estimation": ["agb_projection"],
    "ensemble_agb": [],
    "carbon_stock": ["bgb_estimation"],
    "npp_trends": [],
    "validation": ["carbon_stock"],
}
```

---

### 17. No Memory Profiling or Logging Per Stage

**Problem:** Large raster operations at national scale (100m resolution) can consume several GB of RAM. No memory tracking exists, making it hard to diagnose OOM errors or plan resource requirements.

**Recommendation:** Add memory logging to `pipeline_runner.py`:
```python
import psutil
import os

process = psutil.Process(os.getpid())
memory_mb = process.memory_info().rss / 1024 / 1024
LOGGER.info("Stage %s complete. Memory usage: %.0f MB", stage, memory_mb)
```

---

### 18. `plt.close(figure)` Not Protected by `finally` Block

**Files:** `src/forest_carbon/plots.py` — `save_raster_map`, `save_scatter_plot`, `save_line_plot`

**Current code:**
```python
figure.savefig(output, dpi=300)
plt.close(figure)
```

**Problem:** If `figure.savefig` raises an exception (disk full, permission denied, invalid path), `plt.close(figure)` is never called, leaking matplotlib figure memory.

**Recommended fix:**
```python
try:
    figure.savefig(output, dpi=300)
finally:
    plt.close(figure)
```

---

### 19. No Static Type Checking (mypy)

**Files:** `pyproject.toml`

**Problem:** The project uses type hints throughout but has no `mypy` configuration. Type errors (e.g., passing `str` where `Path` is expected) are only caught at runtime.

**Recommendation:** Add to `pyproject.toml`:
```toml
[project.optional-dependencies]
dev = [
  "mypy>=1.8",
  "types-PyYAML",
  "types-requests",
]

[tool.mypy]
python_version = "3.11"
warn_return_any = true
warn_unused_configs = true
disallow_untyped_defs = false  # Enable incrementally
```

---

### 20. Missing Pipeline Stages (Marked as TODO)

Per the concept document (`COMPREHENSIVE_CONCEPT.md`), these stages are not yet implemented:

| Stage | File | Purpose | Research Question |
|-------|------|---------|-------------------|
| SOC Modeling | `soc_modeling.py` | Soil organic carbon from SoilGrids + RothC | RQ1 (SOC baseline) |
| Climate Projection | `climate_projection.py` | CMIP6-driven projections to 2030/2050/2100 | RQ3 (future scenarios) |
| Uncertainty | `uncertainty.py` | Monte Carlo propagation + Sobol variance decomposition | RQ4 (uncertainty sources) |

**Impact:** Cannot answer research questions 3, 4, and 5 without these stages. These are **core to the scientific objectives** of the project.

---

## Testing Assessment

### Strengths
- ✅ **Excellent test fixtures** (`conftest.py`) with synthetic 10×10 pixel GeoTIFFs, minimal CSVs, and simple shapefiles
- ✅ **Comprehensive coverage** of all 6 implemented pipeline stages
- ✅ **Tests for utilities**: raster I/O, vector loading, metrics, plots, config, runtime
- ✅ **Deterministic fixtures** with `random_state=42` for reproducibility
- ✅ **16 test files** covering most code paths

### Gaps
- ❌ No **end-to-end integration test** running all 6 stages in sequence
- ❌ No tests for **edge cases**: empty rasters, no valid pixels, all-NaN inputs, zero GEDI points
- ❌ No tests for **error handling**: what happens when a stage fails? Is the manifest written?
- ❌ No tests for `gee_exports.py` (mock-based tests are possible)
- ❌ No tests for `downloads.py` (mock `requests.get`)
- ❌ No **performance or regression tests**: memory benchmarks, runtime thresholds
- ❌ Coverage excludes `cli.py`, `downloads.py`, `gee_exports.py` per `pyproject.toml` config

---

## Recommendations by Effort/Impact

### Quick Wins (< 1 hour each, high impact)
1. **#1** — Add `try/finally` to pipeline runner
2. **#5** — Warn on unknown config keys
3. **#7** — Fix `entry.__dict__` → `asdict()` in manifest
4. **#14** — Add empty-data checks to ensemble and validation stages
5. **#18** — Wrap `plt.close` in `finally` blocks

### Moderate Effort (2-4 hours each, high impact)
6. **#2** — Fix GEE authentication for automated environments
7. **#3** — Use config-driven date ranges in GEE exports
8. **#4** — Stop recomputing BGB in carbon_stock stage
9. **#10** — Implement spatial block cross-validation
10. **#13** — Add CRS validation to `pixel_area_hectares`

### Larger Effort (half-day+, high impact)
11. **#8** — Add retry logic to downloads
12. **#9** — Use memory-mapped arrays for NPP stack
13. **#6** — Cache ratio raster across stages
14. **#20** — Implement missing pipeline stages (SOC, climate, uncertainty)

---

## Positive Notes

Several aspects of this codebase are **exemplary** and worth highlighting:

- **Scientific concept document** is thorough, well-referenced, and serves as an excellent design specification
- **Centralized YAML configuration** for all paths, constants, and column mappings
- **Versioned outputs** with git hash + timestamp for full reproducibility
- **Artifact manifest** (CSV) tracking every output with units, stage, and description
- **Preflight/smoke/sanity checks** at multiple levels before and during execution
- **Carbon pool standards** documented with explicit units (t/ha, tC/ha, CO₂e)
- **Reproducible seeds** (`random_seed: 42`) for all stochastic steps
- **Clean package structure** with proper `pyproject.toml`, type hints, and modern Python practices
- **Comprehensive test suite** with synthetic fixtures — rare in geospatial/scientific codebases
- **Scientific integrity mandates** in `GEMINI.md` preventing silent errors and protecting raw data

---

## Summary Table

| # | Priority | Issue | Files | Impact |
|---|----------|-------|-------|--------|
| 1 | 🔴 | No error handling in pipeline runner | `pipeline_runner.py` | Data loss on failure |
| 2 | 🔴 | GEE auth hangs in automation | `gee_exports.py` | Unexplained hangs |
| 3 | 🔴 | Hardcoded GEE date ranges | `gee_exports.py` | Config changes ignored |
| 4 | 🔴 | BGB recomputed in carbon_stock | `carbon_stock.py` | Wasteful + inconsistent |
| 5 | 🔴 | Config silently drops typos | `config.py` | Hidden configuration errors |
| 6 | 🟡 | Ratio raster read every time | `bgb_estimation.py` | Redundant I/O |
| 7 | 🟡 | `__dict__` fails with slots | `manifest.py` | Runtime crash |
| 8 | 🟡 | No download retry logic | `downloads.py` | Wasted bandwidth |
| 9 | 🟡 | NPP stack loads fully into memory | `npp_trends.py` | OOM risk |
| 10 | 🟡 | Non-spatial CV violates methodology | `ensemble_agb.py` | Inflated R² scores |
| 11 | 🟢 | Redundant `_valid_pairs` calls | `metrics.py` | Minor waste |
| 12 | 🟢 | Scatter plot cuts off data | `plots.py` | Visual artifacts |
| 13 | 🟢 | No CRS validation in pixel area | `raster_utils.py` | Incorrect carbon totals |
| 14 | 🟢 | Missing empty-data checks | Multiple pipelines | Cryptic errors |
| 15 | 🟢 | Smoke test checks legacy R scripts | `run_smoke_test.ps1` | Outdated verification |
| 16 | 🔵 | No stage dependency validation | `pipeline_runner.py` | User confusion |
| 17 | 🔵 | No memory profiling | `pipeline_runner.py` | Hard to debug OOM |
| 18 | 🔵 | `plt.close` not in finally | `plots.py` | Memory leaks |
| 19 | 🔵 | No mypy type checking | `pyproject.toml` | Runtime type errors |
| 20 | 🔵 | Missing SOC/climate/uncertainty stages | `pipelines/` | Incomplete science |
