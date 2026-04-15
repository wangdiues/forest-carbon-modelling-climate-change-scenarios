# Forest Carbon Project: 10/10 Academic Paper Plan

**Date:** 2026-04-11
**Target:** Turn the repository from a promising prototype into a paper-grade, reproducible, scientifically defensible research package.
**Baseline used for this plan:** approximately `4/10` for academic-paper readiness.

## What "10/10" Means

A `10/10` paper-ready project is not just code that runs. It must satisfy all of the following:

- The repository runs end-to-end from a clean environment.
- The data inventory, config, code, and manuscript claims all match.
- Spatial calculations are geodetically correct.
- The core model is scientifically defensible and clearly validated.
- Validation is resistant to spatial leakage and overoptimistic metrics.
- Uncertainty is quantified, not implied.
- Figures, tables, and outputs are publication-ready and reproducible.
- A reviewer can trace every number in the paper back to code, data, and versioned outputs.

## Current Blockers

These are the issues currently preventing a top-tier paper:

- The pipeline cannot finalize successfully because manifest writing is broken.
- The main carbon summary can be wrong because pixel area is computed from geographic degrees.
- The current AGB projection model is too weak for publication as a main result.
- Ensemble weighting uses an assumed reference `R2` instead of empirically derived performance.
- Validation uses random `KFold` instead of spatial block cross-validation.
- The concept document claims SOC, CMIP6 projection, disturbance, and uncertainty workflows that are not implemented.
- The dataset manifest, config, and actual files are inconsistent.
- The real config still fails preflight because required Sentinel predictors are missing.

## Strategy Decision

There are two realistic routes:

### Route A: Fastest publishable paper

Scope the paper to a **historical Bhutan biomass and carbon mapping study (2014-2024)** with strong validation and uncertainty.

- Expected ceiling after solid execution: `8.5-9.0/10`
- Best for: getting a paper submitted sooner

### Route B: True 10/10 against the current concept

Deliver the full concept: **historical mapping + SOC + climate projections to 2100 + disturbance + uncertainty decomposition**.

- Expected ceiling after full execution: `9.5-10/10`
- Best for: flagship paper, thesis chapter, or top-journal target

**Recommendation:** use a two-step publication strategy.

- Paper 1: historical AGB/BGB/carbon/NPP with strong validation
- Paper 2: climate-driven future carbon projection with SOC and uncertainty

If you insist on a single `10/10` paper, follow the full roadmap below.

## Roadmap

## Phase 1: Make the Repository Reproducible

**Priority:** Critical
**Goal:** anyone can run the project without hidden fixes.
**Target score after completion:** `6/10`

### Tasks

- Fix manifest writing so every successful or failed run writes provenance.
- Make `forest_carbon` importable in a clean environment without manual `PYTHONPATH` hacks.
- Make `pytest` pass from the repo root.
- Ensure `preflight`, `smoke`, `sanity`, and at least one real `run` command complete successfully.
- Add a pinned environment file or lockfile.
- Add a one-command setup path for a new machine.
- Make output manifests and run metadata reliable.

### Acceptance Criteria

- `pip install -e .[dev]` works from a clean virtual environment.
- `pytest` passes without manual path edits.
- `python -m forest_carbon preflight --config config/scenarios.yaml` passes.
- `python -m forest_carbon run --config config/scenarios.yaml --stage agb_projection` completes and writes a manifest.
- Every output run is versioned and recoverable.

## Phase 2: Fix Geospatial and Accounting Correctness

**Priority:** Critical
**Goal:** eliminate quantitative errors that would invalidate results.
**Target score after completion:** `7/10`

### Tasks

- Move all analysis rasters to a defensible projected analysis CRS, or compute geodesic pixel areas correctly.
- Standardize CRS, extent, resolution, and nodata handling across all analysis inputs.
- Verify that resampling choices are appropriate for each raster type.
- Define and enforce a canonical forest mask.
- Recompute all carbon totals after the area fix.
- Add tests that fail when area is computed from geographic degrees.
- Add unit checks for biomass, carbon, and CO2e outputs.

### Acceptance Criteria

- Carbon totals are derived from projected-area pixels, not degree-based affine products.
- All rasters used in arithmetic are aligned and audited.
- Forest and non-forest masking is explicit and documented.
- National summary values can be explained and reproduced from raster totals.

## Phase 3: Audit and Reconcile the Data Layer

**Priority:** High
**Goal:** make the repository honest about what data exists and what is missing.
**Target score after completion:** `7.5/10`

### Tasks

- Reconcile `config/scenarios.yaml`, `data/DATASET_MANIFEST.md`, and the actual filesystem.
- Fix broken paths for Sentinel predictor rasters.
- Decide which files are canonical and which are legacy or provisional.
- Add dataset provenance metadata: source, download date, processing date, version, resolution, units, and checksum.
- Document whether GEDI and NFI are samples, full datasets, or filtered subsets.
- Remove contradictory "missing" labels for files that are already present.

### Acceptance Criteria

- The dataset manifest matches the real repository contents.
- The config points only to real, verified inputs.
- Every major input used in the paper has provenance and units documented.
- Preflight failures indicate real problems, not stale documentation.

## Phase 4: Redesign the Historical Biomass Modeling

**Priority:** High
**Goal:** replace weak or ad hoc modeling with something publishable.
**Target score after completion:** `8.5/10`

### Tasks

- Retire the single global no-intercept `AGB change ~ EVI change` model as the main scientific model.
- Build a model comparison framework for historical AGB estimation and short-horizon projection.
- Test candidate models such as:
- Hierarchical GAM
- Random Forest
- Gradient boosting
- Stratified forest-type models
- Use predictors that are scientifically motivated and actually available.
- Explicitly justify temporal design and projection assumptions.
- Remove the hardcoded ensemble reference `R2`.
- Derive ensemble weighting from external validation, stacked regression, or a properly justified fusion method.
- Add residual diagnostics, bias analysis, and stratified performance summaries.

### Acceptance Criteria

- The final historical model beats the current baseline by a meaningful margin.
- The chosen model is selected by documented criteria, not convenience.
- The paper can defend why the model is ecologically meaningful and not just predictive.
- The historical model has a clear train/validation/test story.

## Phase 5: Replace Naive Validation with Spatially Defensible Validation

**Priority:** High
**Goal:** produce results a reviewer cannot dismiss as spatial leakage.
**Target score after completion:** `9/10` for the historical paper.

### Tasks

- Replace random `KFold` with spatial block cross-validation.
- Define blocks using ecologically sensible distance or geographic tiling.
- Stratify evaluation by forest type, elevation band, and biomass class.
- Separate model selection from final evaluation.
- Report proper metrics:
- RMSE
- MAE
- bias
- true coefficient of determination where appropriate
- calibration / interval coverage if uncertainty is modeled
- Produce residual maps and error-by-stratum plots.
- Check whether high-biomass areas are systematically underpredicted.

### Acceptance Criteria

- Validation metrics drop only modestly under spatial CV, or any degradation is clearly discussed.
- Metric definitions are correct and unambiguous.
- The manuscript can say "validation accounts for spatial autocorrelation" and mean it.

## Phase 6: Complete the Missing Carbon Pools

**Priority:** High
**Goal:** align the code with the carbon-accounting claims.
**Target score after completion:** `9.2/10`

### Tasks

- Implement SOC baseline from SoilGrids.
- Decide whether SOC projection uses RothC, an empirical alternative, or is moved to a second paper.
- Add dead wood and litter pools if they remain part of the manuscript claims.
- Clearly separate biomass-only carbon results from whole-ecosystem carbon results.
- Add stratified summaries by forest type, elevation band, and district.

### Acceptance Criteria

- The paper does not claim whole-ecosystem carbon if only biomass carbon is modeled.
- If SOC is included, it is computed transparently and validated as far as data allow.
- All carbon pools included in figures are actually implemented in code.

## Phase 7: Build the Future Projection Engine

**Priority:** High
**Goal:** make the project match the 2014-2100 concept.
**Target score after completion:** `9.5/10`

### Tasks

- Implement CMIP6 climate ingestion and scenario management.
- Decide on the core projection framework:
- hierarchical GAM
- boosted trees
- Bayesian spatio-temporal model
- Add mechanistic climate variables such as VPD, PET, and water balance where justified.
- Add extrapolation diagnostics such as MESS or an equivalent novelty analysis.
- Add disturbance covariates or separate disturbance scenarios.
- Produce 2030, 2050, and 2100 outputs under the selected SSPs.
- Clearly distinguish interpolation from extrapolation risk.

### Acceptance Criteria

- Every future map is generated by implemented, documented code.
- Novel climate space is flagged and uncertainty is expanded or caveated there.
- Future projections are supported by historical sensitivity analysis, not just raster substitution.

## Phase 8: Add Full Uncertainty Propagation

**Priority:** High
**Goal:** move from deterministic maps to paper-grade inference.
**Target score after completion:** `9.8/10`

### Tasks

- Quantify uncertainty for AGB prediction.
- Quantify uncertainty for root-to-shoot conversion.
- Quantify uncertainty for SOC if included.
- Quantify climate ensemble spread for future runs.
- Propagate uncertainty through carbon totals and scenario summaries.
- Add variance decomposition or sensitivity analysis.
- Report interval coverage and not just point estimates.

### Acceptance Criteria

- Maps include uncertainty, not only means.
- Tables report confidence or credible intervals.
- The discussion identifies which uncertainty source dominates where.

## Phase 9: Prepare the Paper Package

**Priority:** High
**Goal:** turn the codebase into a submission-ready research product.
**Target score after completion:** `10/10`

### Tasks

- Freeze a release candidate of the code and data manifest.
- Generate all final figures and tables from scripts, not manual edits.
- Write a methods appendix that mirrors the real implementation.
- Add a results reproducibility notebook or script bundle.
- Create a full limitations section aligned with actual evidence.
- Archive code and non-sensitive metadata for DOI deposition.
- Create a reviewer replication checklist.

### Acceptance Criteria

- A fresh run recreates the paper figures and tables.
- The manuscript claims exactly match the implemented workflow.
- A reviewer can inspect the repo and find no major mismatch between methods and results.

## Immediate 30-Day Action Plan

If the goal is to move fastest toward a serious paper, do these in order:

1. Fix `manifest.py` and make the pipeline finalize cleanly.
2. Make the package and tests runnable from a clean environment.
3. Fix the CRS and area accounting bug before trusting any totals.
4. Reconcile config paths and dataset manifest entries.
5. Generate or import the missing Sentinel predictors so preflight passes.
6. Replace misleading `R2` reporting with correct metric definitions.
7. Implement spatial block CV for the ensemble stage.
8. Remove the hardcoded ensemble reference `R2` and replace it with empirical weighting.
9. Rebuild the AGB historical model and compare multiple alternatives.
10. Regenerate historical results and decide whether Paper 1 should be historical-only.

## Recommended Deliverables

These deliverables would move the project from "interesting repo" to "paper package":

- `review/reproducibility_checklist.md`
- `review/data_provenance_table.csv`
- `review/model_selection_protocol.md`
- `review/validation_protocol.md`
- `review/paper_outline_historical.md`
- `review/paper_outline_future_projections.md`

## Score Ladder

Use this as a practical progress gauge:

- `4/10`: prototype with real potential, but not paper-safe
- `6/10`: pipeline reproducible and runnable
- `7/10`: geospatial accounting and data layer corrected
- `8.5/10`: strong historical paper possible
- `9.5/10`: future projection paper mostly defensible
- `10/10`: claims, code, data, validation, and uncertainty all align

## Bottom Line

The project can become excellent, but not by polishing the current write-up first. The order matters:

1. fix reproducibility
2. fix quantitative correctness
3. strengthen the historical model and validation
4. only then add future projections, SOC, and uncertainty
5. write the paper last, once the code and claims actually match

If you follow this sequence, the project can plausibly reach `10/10`. If you skip the first three phases and start drafting the manuscript now, the paper will almost certainly overclaim relative to the implementation.
