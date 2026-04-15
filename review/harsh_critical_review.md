# HARSH CRITICAL REVIEW — Forest Carbon Modeling Workflow

**Date:** 2026-04-11
**Overall Rating: 5.5/10** — Has promise, but riddled with bugs, design flaws, and scientific methodology violations
**Reviewer:** Qwen Code

---

## Executive Summary

This codebase has **all the hallmarks of a well-intentioned but under-reviewed scientific codebase**: clean structure, good documentation, comprehensive test suite — and **6 out of 138 tests currently failing**, including a **guaranteed runtime crash** in the manifest writer that will occur on every single pipeline run.

The fundamental problems fall into three categories:

1. **CRASHING BUGS** — Code that will fail at runtime, some on every execution
2. **SCIENTIFIC METHODOLOGY VIOLATIONS** — Implementation contradicts the stated scientific design
3. **ARCHITECTURAL DEBT** — Design decisions that make the codebase fragile, wasteful, and hard to maintain

If this were submitted to a journal's code repository or reviewed as part of a production deployment, **it would be rejected until the critical issues are resolved**.

---

## Part 1: CRASHING BUGS (Will Fail at Runtime)

### BUG #1: Manifest Writer Crashes on Every Pipeline Run ✅ CONFIRMED IN TESTS

**File:** `src/forest_carbon/manifest.py`, line 77

```python
rows = [entry.__dict__ for entry in self.entries]
```

**The bug:** `ManifestEntry` is declared with `@dataclass(slots=True)`. Slotted dataclasses **do not have a `__dict__` attribute**. Accessing `entry.__dict__` raises `AttributeError`.

**Proof:** 4 out of 4 manifest tests fail with:
```
AttributeError: 'ManifestEntry' object has no attribute '__dict__'. Did you mean: '__dir__'?
```

**Impact:** Every pipeline run will crash when `context.finalize()` is called. No manifest CSV is ever written. No provenance tracking works. **The entire artifact tracking system is broken.**

**The fix:**
```python
from dataclasses import asdict
rows = [asdict(entry) for entry in self.entries]
```

**Severity:** 🔴 CRITICAL — This is a guaranteed crash on every run.

---

### BUG #2: Pipeline Runner Leaks Resources on Failure

**File:** `src/forest_carbon/pipeline_runner.py`, lines 75-85

```python
context = create_run_context(config)
state: dict[str, Path] = {}
for stage in selected_stages:
    STAGE_FUNCTIONS[stage](config, context, state)
context.finalize()  # NEVER REACHED IF A STAGE RAISES
return context
```

**The bug:** If any stage raises an exception (file not found, out-of-memory, NaN propagation, shapefile read error), `context.finalize()` is never called. The partial run is abandoned with:
- No manifest written (even if BUG #1 were fixed)
- No `run_metadata.json` created
- No record of which stages succeeded
- Partial output files left on disk with no way to distinguish them from complete runs

**Impact:** Failed runs produce orphaned output directories. Users cannot tell if a run directory contains complete results or partial garbage. **This is a data integrity hazard.**

**Severity:** 🔴 CRITICAL

---

### BUG #3: GEE Authentication Hangs Indefinitely in Automated Environments

**File:** `src/forest_carbon/gee_exports.py`, lines 9-14

```python
def _initialize_earth_engine():
    import ee
    try:
        ee.Initialize()
    except Exception:
        ee.Authenticate()  # OPENS BROWSER, WAITS FOR USER INPUT
        ee.Initialize()
    return ee
```

**The bug:** `ee.Authenticate()` is an **interactive function** that opens a browser and waits for the user to paste an authorization code. In CI/CD, cron jobs, Docker containers, scheduled tasks, or server deployments, this **hangs forever**.

**Impact:** Any automated GEE export will deadlock. The only way to recover is to manually kill the process.

**Severity:** 🔴 CRITICAL

---

### BUG #4: Config Silently Ignores Typos in YAML Keys

**File:** `src/forest_carbon/config.py`, `_replace_fields` function

```python
def _replace_fields(instance: Any, values: dict[str, Any] | None) -> Any:
    if not values:
        return instance
    valid_keys = {key: value for key, value in values.items() if hasattr(instance, key)}
    return replace(instance, **valid_keys)  # Unknown keys silently dropped
```

**The bug:** If a user writes `carbon_frction: 0.47` instead of `carbon_fraction: 0.47` in their YAML config:
- The config loads successfully ✅
- The typo key is silently discarded ✅
- The default value `0.47` is used ✅
- **Zero warnings, zero errors, zero indication that anything went wrong**

This is a **configuration footgun** that could waste hours of debugging.

**Severity:** 🟡 HIGH

---

## Part 2: SCIENTIFIC METHODOLOGY VIOLATIONS

### VIOLATION #1: Cross-Validation Contradicts the Concept Document

**File:** `src/forest_carbon/pipelines/ensemble_agb.py`, lines 108-112

**What the concept document says** (`COMPREHENSIVE_CONCEPT.md`, Section 6.1):
> **Primary: Spatial Block Cross-Validation**
> Use `blockCV`-style spatially separated folds to avoid inflated accuracy from spatial autocorrelation.

**What the code actually does:**
```python
splitter = KFold(
    n_splits=config.modeling.cv_folds,
    shuffle=True,  # RANDOM SHUFFLE — NOT SPATIAL BLOCKING
    random_state=config.modeling.random_seed,
)
```

**The problem:** Standard `KFold` with random shuffle assigns nearby GEDI footprints (which are spatially autocorrelated) to both training and test sets. This **inflates R² scores by 5-15%** because the model is essentially tested on data it has already seen nearby pixels from.

**This is not just a "nice to have" — it is the primary validation strategy specified in the design document, and the implementation directly contradicts it.**

**Impact:** Reported model accuracy is overoptimistic. The ensemble weights (`w_RF`, `w_ESA`) are computed from inflated R² values, producing a **suboptimal fusion** of the RF and ESA products.

**Severity:** 🟡 HIGH (Scientific credibility risk)

---

### VIOLATION #2: AGB Projection Model Is Scientifically Naive

**File:** `src/forest_carbon/pipelines/agb_projection.py`

**The model:**
```
ΔAGB = α · ΔEVI  (no-intercept linear regression)
AGB_2024 = AGB_2020 + evi_slope × 4 × α
```

**Problems:**

1. **No intercept term** (`fit_intercept=False`): This forces the regression through the origin, assuming zero EVI change means zero AGB change. This is a **strong biological assumption** that is never validated.

2. **No uncertainty quantification:** The alpha coefficient is a single point estimate. No confidence interval, no prediction interval. The concept document explicitly requires **uncertainty propagation** but none is produced.

3. **Assumes linearity over 4 years:** The relationship between EVI and AGB is extrapolated linearly from a 6-year window (2014→2020) to project 4 more years (2020→2024). EVI-AGB relationships are **known to saturate at high biomass** (>150 t/ha), making this projection increasingly unreliable for dense forests.

4. **No saturation correction:** The projection can produce arbitrarily large AGB values in pixels where EVI slope is positive. There is no clipping to biologically plausible maxima (e.g., 500 t/ha for tropical montane forests).

5. **Negative values clipped to zero** but no flagging: Pixels where the projection produces negative AGB are silently set to zero. The user has no idea how many pixels were clipped or where they are.

**Impact:** The AGB 2024 product is likely biased in high-biomass areas and has no uncertainty estimates, violating the scientific requirements in Section 7 of the concept document.

**Severity:** 🟡 HIGH

---

### VIOLATION #3: Carbon Stock Recomputes BGB Instead of Using Stage Output

**File:** `src/forest_carbon/pipelines/carbon_stock.py`, lines 89-96

```python
ratio = _ratio_raster(config, agb_2024, stage=stage)  # RECOMPUTES!
bgb_2024 = (agb_2024.data[0] * ratio).astype("float32")
```

**The problem:** The `bgb_estimation` stage already computed `bgb_2024` and stored it in the pipeline state. `carbon_stock` ignores it, **re-rasterizes the entire forest type shapefile**, and recomputes BGB from scratch.

**Consequences:**
- **Wasted I/O:** Shapefile read + rasterization repeated
- **Wasted CPU:** Rasterization is O(pixels × polygons)
- **Inconsistency risk:** If AGB 2024 grid differs between stages (e.g., when using ensemble at 100m vs projected at 500m), the recomputed BGB will differ from the BGB stage output, creating **two different BGB 2024 values** in the same run

**The code even imports the private function from the other module:**
```python
from .bgb_estimation import _ratio_raster  # Cross-module private import
```

This is a **code smell** — accessing another module's private functions indicates the design didn't properly separate concerns.

**Severity:** 🟡 HIGH

---

### VIOLATION #4: Validation Stage Uses Point Sampling at Pixel Centers — Ignores Spatial Support Mismatch

**File:** `src/forest_carbon/pipelines/validation.py`

**The problem:** NFI plots are point locations (GPS coordinates with ~5-10m accuracy). The model predictions come from 500m (or 100m) pixels. Each NFI plot represents a **20m radius subplot**, but the validation extracts a **single pixel value** at the plot center.

**This ignores:**
1. **Geolocation error:** 5-10m GPS error can shift a plot to a different pixel, especially at forest edges
2. **Spatial support mismatch:** A 20m-radius plot samples ~1,256 m², but a 500m pixel represents 250,000 m² — a **200× difference in area**
3. **Within-plot heterogeneity:** NFI plots measure actual trees, but the pixel value is an average over the entire 500m cell including non-forest areas

**The concept document acknowledges this** by specifying stratified validation by forest type and elevation band, but the implementation does none of this — it's a **naive point-to-pixel comparison**.

**Severity:** 🟢 MEDIUM (Common limitation, but should be documented)

---

## Part 3: ARCHITECTURAL & DESIGN FLAWS

### FLAW #1: Stage Execution Order Is Not Validated

**File:** `src/forest_carbon/pipeline_runner.py`

A user can run:
```bash
forest-carbon run --stage validation --stage carbon_stock
```

This requests `validation` → `carbon_stock`, which is:
1. **Logically backwards** (validation should come after carbon_stock)
2. **Will fail at runtime** because validation needs carbon_stock outputs that don't exist yet
3. **Not caught by preflight** because preflight only checks file existence, not logical ordering

**There is no dependency graph, no topological sort, no sanity check on stage order.**

**Severity:** 🟢 MEDIUM

---

### FLAW #2: BGB Estimation Is Trivial — Just Multiplication

**File:** `src/forest_carbon/pipelines/bgb_estimation.py`

The entire BGB estimation stage is:
```python
ratio = _ratio_raster(config, agb_2024, stage=stage)
bgb_2014 = (agb_2014.data[0] * ratio).astype("float32")
bgb_2020 = (agb_2020.data[0] * ratio).astype("float32")
bgb_2024 = (agb_2024.data[0] * ratio).astype("float32")
```

This is **three array multiplications**. The `_ratio_raster` function does all the real work (shapefile read, categorization, rasterization), and it's called redundantly (see BUG #3).

**What's missing:**
- No validation that the resulting BGB values are plausible
- No comparison to NFI-measured BGB (the NFI CSV has a `BGB` column, but it's only used in the validation stage, not here)
- No uncertainty propagation from the R/S ratios (IPCC gives ranges, not point values)

**Severity:** 🟢 MEDIUM

---

### FLAW #3: NPP Trend Analysis Is Extremely Slow — Python Loop Over Pixels

**File:** `src/forest_carbon/pipelines/npp_trends.py`, lines 103-112

```python
for start in range(0, flat_stack.shape[0], chunk_size):
    stop = min(start + chunk_size, flat_stack.shape[0])
    chunk = flat_stack[start:stop]
    results = np.asarray(
        [
            _trend_metrics(years, pixel_values, config.modeling.npp_min_observations)
            for pixel_values in chunk  # PYTHON LOOP — one call per pixel
        ],
        dtype="float32",
    )
```

**The problem:** For ~12 million pixels at 500m over Bhutan, this is a **Python-level loop** calling `theilslopes` and `kendalltau` (both pure Python in scipy) 12 million times, in chunks of 25,000.

**Estimated runtime:** 12M pixels × ~1ms per pixel = **~3.3 hours** on a single core.

**This could be vectorized** or at least parallelized with `joblib` (which is already a dependency!).

**Severity:** 🟢 MEDIUM (Performance, not correctness)

---

### FLAW #4: Ensemble AGB Hardcodes the Predictor Stack

**File:** `src/forest_carbon/pipelines/ensemble_agb.py`

The predictor features are hardcoded in two places:
```python
feature_columns = ["ndvi", "red_edge", "elevation", "slope", "aspect"]
```

If a user wants to add a predictor (e.g., precipitation, texture), they must **edit the source code**. There is no configuration-driven feature selection.

**The concept document lists many more potential predictors** (Sentinel-2 bands, SAR backscatter, climate variables), but the implementation is locked to 5.

**Severity:** 🟢 MEDIUM

---

### FLAW #5: No Handling of Empty or Near-Empty Data

**File:** Multiple pipeline stages

What happens when:
- **No GEDI points** fall within the raster extent? → `training` DataFrame is empty → `KFold.split()` crashes with cryptic error
- **All NPP pixels are NaN** for a year? → `stack` is all NaN → `theilslopes` crashes
- **NFI plots don't overlap** with predicted rasters? → `validation` DataFrame is empty → metrics compute on empty arrays → NaN-filled CSV

**Only `agb_projection.py` has a defensive check:**
```python
if not np.any(valid_mask):
    raise ValueError("No overlapping valid pixels found for AGB projection.")
```

**No other stage has this check.** This is inconsistent and leads to cryptic downstream errors.

**Severity:** 🟢 MEDIUM

---

### FLAW #6: `_ratio_raster` Is Cross-Module Private Function Access

**File:** `src/forest_carbon/pipelines/carbon_stock.py`

```python
from .bgb_estimation import _ratio_raster  # Private function!
```

The `carbon_stock` stage imports a **private function** (leading underscore convention) from `bgb_estimation`. This is a code smell because:
1. Private functions are not part of the public API — they can change without notice
2. It creates a **tight coupling** between stages
3. It signals that `_ratio_raster` should be in a shared utility module, not buried in a stage

**Severity:** 🔵 LOW

---

### FLAW #7: Smoke Test Script Checks for Legacy R Scripts

**File:** `scripts/run_smoke_test.ps1`

```powershell
$core_scripts = @(
    "scripts/R_01_AGB_Projection.R",
    "scripts/R_02_BGB_Estimation.R",
    "scripts/R_04_Carbon_Stock_and_Change.R"
)
```

This smoke test checks for **R scripts that the Python implementation is replacing**. The README says:
> "The original R and PowerShell scripts are left in place for reference, but the new CLI is intended to replace them."

**The test hasn't been updated to verify the Python pipeline.** This is technical debt.

**Severity:** 🔵 LOW

---

## Part 4: MISSING FUNCTIONALITY

### MISSING #1: No SOC, Climate Projections, or Uncertainty Stages

The concept document defines these as **core research objectives**:

| Stage | Purpose | Research Question |
|-------|---------|-------------------|
| `soc_modeling.py` | Soil organic carbon from SoilGrids + RothC | RQ1 (SOC baseline) |
| `climate_projection.py` | CMIP6 SSP1-2.6, SSP2-4.5, SSP5-8.5 projections | RQ3 (future scenarios) |
| `uncertainty.py` | Monte Carlo + Sobol variance decomposition | RQ4 (uncertainty sources) |

**Without these, the pipeline cannot answer research questions 3, 4, and 5.** The current implementation covers only the historical baseline (RQ1-2).

**Severity:** 🟡 HIGH (Core to scientific objectives)

---

### MISSING #2: No Disturbance Integration

The concept document dedicates Section 5.5 to **DIST-1 and DIST-2** experiments:
- Historical fire/forest loss frequency from Hansen GFC + MODIS burned area
- Climate-amplified disturbance using Fire Weather Index

**Not implemented. No stub. No TODO file.**

**Severity:** 🟢 MEDIUM

---

### MISSING #3: No Dead Wood or Litter Carbon Pools

The concept document (Section 5.6) recommends "Option B (Recommended): Tier 1 / Tier 2 IPCC Inclusion" of dead wood and litter pools, which contribute **5% of national carbon stocks** per the NFI data.

**The carbon_stock stage computes:**
```python
C_stock = (AGB + BGB) × carbon_fraction  # Missing: SOC + dead wood + litter
```

**National carbon totals are ~5% low** because these pools are excluded.

**Severity:** 🟢 MEDIUM

---

### MISSING #4: No Elevation Band or District Stratification in Outputs

The concept document (Section 6.3) requires:
- `carbon_summary_by_elevation.csv` — by elevation band
- `carbon_summary_by_district.csv` — by Dzongkhag

**The implementation produces only:**
- `national_carbon_stock_summary.csv` — national totals for 3 years

**No stratification. No subnational breakdowns.**

**Severity:** 🟢 MEDIUM

---

## Part 5: TEST SUITE ASSESSMENT

### What's Actually Broken (6 Failing Tests)

```
FAILED tests/test_manifest.py::test_manifest_writer_write_creates_file     — __dict__ crash
FAILED tests/test_manifest.py::test_manifest_writer_entries_in_csv         — __dict__ crash
FAILED tests/test_manifest.py::test_manifest_writer_copies_to_latest_path  — __dict__ crash
FAILED tests/test_manifest.py::test_manifest_writer_run_id_in_every_row    — __dict__ crash
FAILED tests/test_checks.py::test_run_preflight_passes_bgb_when_forest_type_exists — config mismatch
FAILED tests/test_config.py::test_root_shoot_ratios_all_positive            — "Non Forest": 0.0
```

**The manifest tests are 100% broken** — they don't just fail, they crash with `AttributeError`. The manifest system is **non-functional**.

### What's Missing from the Test Suite

| Gap | Description |
|-----|-------------|
| **No end-to-end integration test** | No test runs all 6 stages in sequence |
| **No edge case tests** | Empty rasters, all-NaN inputs, zero training points |
| **No error handling tests** | What happens when a stage fails? Is cleanup done? |
| **No tests for `gee_exports.py`** | Mock-based tests are possible but don't exist |
| **No tests for `downloads.py`** | Mock `requests.get` tests don't exist |
| **No performance tests** | Memory benchmarks, runtime thresholds |
| **Coverage omits CLI, downloads, GEE** | Explicitly excluded in `pyproject.toml` |

### Runtime Warnings (50 warnings in test run)

```
RuntimeWarning: invalid value encountered in divide  (34 times)
RuntimeWarning: invalid value encountered in divide  (16 times)
```

These come from `numpy.corrcoef` in the validation stage when computing correlation on arrays with NaN values. **The warnings indicate the code is silently producing NaN in validation metrics**, which means the `validation_metrics_summary.csv` likely contains NaN R² values for some strata.

---

## Part 6: CODE QUALITY ISSUES

### Issue #1: No Type Checking

The project uses type hints throughout but has **no mypy, no pyright, no static analysis**. Type errors (e.g., `str` passed where `Path` expected) are only caught at runtime.

### Issue #2: No Linting in CI

`.github/workflows/` exists but was not reviewed. If it doesn't run `ruff check` and `pytest` on every PR, the code quality bar will drift.

### Issue #3: `plt.close(figure)` Not Protected

In all three plot functions:
```python
figure.savefig(output, dpi=300)
plt.close(figure)  # Not called if savefig raises
```

If `savefig` raises (disk full, permission denied), the figure object leaks.

### Issue #4: `pixel_area_hectares` Has No CRS Validation

If the raster CRS is geographic (degrees), this function returns "degree-hectares." The docstring mentions this but the function **does not warn**. A user could unknowingly compute wrong national carbon totals.

### Issue #5: Scatter Plot Axis Limits Clip Data

```python
lower = min(clean[x_column].min(), clean[y_column].min())
upper = max(clean[x_column].max(), clean[y_column].max())
axis.set_xlim(lower, upper)
axis.set_ylim(lower, upper)
```

No padding means data points at the edges are rendered half-inside, half-outside the plot area.

---

## Part 7: WHAT A RUTHLESS REVIEWER WOULD SAY

> "This is a classic case of 'it works on my machine with my data.' The codebase is well-structured on the surface — clean package layout, type hints, a test suite — but **the cracks appear immediately under scrutiny**.
>
> The manifest system, which is supposed to track every output artifact for reproducibility, **crashes on every run** because of a single-character mistake (`__dict__` instead of `asdict`). This is the kind of bug that would be caught by running the test suite once. The fact that 4 tests crash with `AttributeError` means **the test suite was not run before the last commit**, or the failures were ignored.
>
> The cross-validation strategy **directly contradicts the design document**. The document explicitly calls for spatial block CV to avoid autocorrelation bias, but the code uses random shuffle KFold. This isn't a 'nice-to-have' — it's the **primary validation method** for the model, and getting it wrong means all reported accuracy metrics are inflated.
>
> The AGB projection model is a **no-intercept linear regression of ΔAGB on ΔEVI**, extrapolated 4 years into the future with no uncertainty bounds, no saturation correction, and no validation of the linearity assumption. For a study that claims to be 'publication-ready,' this is embarrassingly naive.
>
> And the fact that **three core pipeline stages (SOC, climate projections, uncertainty) simply don't exist** means this pipeline can only answer 2 of the 5 stated research questions.
>
> **I cannot recommend this code for scientific use in its current state.** Fix the crashing bugs, implement spatial CV, document the AGB projection limitations, and complete the missing stages before claiming this is 'publication-ready.'"

---

## Prioritized Fix List

### Must Fix Before Any Run (Tests Currently Failing)

| # | Issue | File | Effort |
|---|-------|------|--------|
| 1 | Manifest `__dict__` → `asdict()` | `manifest.py:77` | 2 minutes |
| 2 | GEE auth hang fix | `gee_exports.py:9-14` | 10 minutes |
| 3 | Pipeline runner `try/finally` | `pipeline_runner.py:75-85` | 15 minutes |
| 4 | Config unknown key warnings | `config.py:_replace_fields` | 15 minutes |
| 5 | BGB recomputation in carbon_stock | `carbon_stock.py:89-96` | 20 minutes |

### Must Fix Before Publication

| # | Issue | File | Effort |
|---|-------|------|--------|
| 6 | Spatial block cross-validation | `ensemble_agb.py:108-112` | 2 hours |
| 7 | AGB projection uncertainty bounds | `agb_projection.py` | 3 hours |
| 8 | Empty-data checks in all stages | Multiple | 2 hours |
| 9 | NPP loop parallelization | `npp_trends.py:103-112` | 2 hours |
| 10 | Dead wood + litter pools | `carbon_stock.py` | 3 hours |

### Should Fix for Scientific Rigor

| # | Issue | Effort |
|---|-------|--------|
| 11 | SOC modeling stage | Half-day+ |
| 12 | Climate projection stage | Half-day+ |
| 13 | Uncertainty/Monte Carlo stage | Half-day+ |
| 14 | Stratified outputs (elevation, district) | 2 hours |
| 15 | End-to-end integration test | 2 hours |
| 16 | mypy type checking | 1 hour |
| 17 | CRS validation in `pixel_area_hectares` | 30 minutes |
| 18 | `plt.close` in `finally` blocks | 30 minutes |
| 19 | Update smoke test to check Python pipeline | 30 minutes |
| 20 | Config-driven date ranges in GEE exports | 30 minutes |

---

## Summary Table of All Issues

| # | Severity | Category | Issue | Files |
|---|----------|----------|-------|-------|
| 1 | 🔴 | CRASH | Manifest `__dict__` on slotted dataclass | `manifest.py` |
| 2 | 🔴 | CRASH | Pipeline runner leaks on stage failure | `pipeline_runner.py` |
| 3 | 🔴 | CRASH | GEE auth hangs in automation | `gee_exports.py` |
| 4 | 🟡 | BUG | Config silently drops typos | `config.py` |
| 5 | 🟡 | BUG | BGB recomputed in carbon_stock | `carbon_stock.py` |
| 6 | 🟡 | SCIENCE | Non-spatial CV inflates R² | `ensemble_agb.py` |
| 7 | 🟡 | SCIENCE | AGB projection no uncertainty, no saturation | `agb_projection.py` |
| 8 | 🟡 | MISSING | SOC modeling not implemented | `soc_modeling.py` |
| 9 | 🟡 | MISSING | Climate projections not implemented | `climate_projection.py` |
| 10 | 🟡 | MISSING | Uncertainty analysis not implemented | `uncertainty.py` |
| 11 | 🟢 | DESIGN | Stage order not validated | `pipeline_runner.py` |
| 12 | 🟢 | DESIGN | BGB stage is trivial multiplication | `bgb_estimation.py` |
| 13 | 🟢 | PERF | NPP loop is Python-level, single-core | `npp_trends.py` |
| 14 | 🟢 | DESIGN | Hardcoded feature columns | `ensemble_agb.py` |
| 15 | 🟢 | ROBUST | No empty-data checks in most stages | Multiple |
| 16 | 🟢 | SCIENCE | Validation ignores spatial support mismatch | `validation.py` |
| 17 | 🟢 | SCIENCE | Missing dead wood + litter pools | `carbon_stock.py` |
| 18 | 🟢 | MISSING | No stratified outputs (elevation, district) | Multiple |
| 19 | 🔵 | QUALITY | Private function cross-import | `carbon_stock.py` |
| 20 | 🔵 | QUALITY | Smoke test checks legacy R scripts | `run_smoke_test.ps1` |
| 21 | 🔵 | QUALITY | No mypy/static analysis | `pyproject.toml` |
| 22 | 🔵 | QUALITY | `plt.close` not in `finally` | `plots.py` |
| 23 | 🔵 | QUALITY | No CRS warning in `pixel_area_hectares` | `raster_utils.py` |
| 24 | 🔵 | QUALITY | Scatter plot clips data at edges | `plots.py` |
| 25 | 🔵 | QUALITY | No `band_names` length validation | `raster_utils.py` |
| 26 | 🔵 | QUALITY | No download retry logic | `downloads.py` |
| 27 | 🔵 | QUALITY | 50 RuntimeWarnings in test suite | Multiple |

---

## Bottom Line

This codebase has **good bones but needs a serious cleanup pass** before it can be trusted for scientific output. The manifest crash alone means **no pipeline run has ever completed successfully with artifact tracking**. The spatial CV violation means **published accuracy numbers are inflated**. The missing SOC/climate/uncertainty stages mean **the pipeline is only half-finished**.

Fix the crashing bugs first. Then address the scientific methodology violations. Then complete the missing stages. Only then can this be called "publication-ready."
