# Manuscript Placeholder Map

**Purpose:** Map every `[[placeholder]]` in the draft manuscript files to the exact analysis output, table, figure, or decision that should fill it.

**Important rule:** Do not fill placeholders from memory. Fill them only from versioned outputs or finalized methodological decisions.

## 1. Status Key

- `Ready` = can be filled from existing, trustworthy outputs
- `Blocked` = depends on code fixes or reruns before the value is trustworthy
- `Future` = depends on analyses not yet fully implemented
- `Decision` = depends on a final manuscript scope or modeling decision

## 2. High-Level Guidance

Before filling placeholders:

1. Fix reproducibility and manifest writing
2. Fix CRS / area accounting
3. Re-run the historical pipeline end-to-end
4. Finalize model selection and spatial validation
5. Only then fill the historical placeholders
6. Only fill future-projection placeholders if the full future workflow is implemented

## 3. Source Outputs to Expect

These are the main output files that should eventually populate the manuscript.

### Historical outputs

- `outputs/runs/<run_id>/tables/national_carbon_stock_summary.csv`
- `outputs/runs/<run_id>/tables/validation_metrics_summary.csv`
- `outputs/runs/<run_id>/tables/validation_points_with_predictions.csv`
- `outputs/runs/<run_id>/tables/national_average_npp.csv`
- `outputs/runs/<run_id>/tables/rf_model_cv_performance.csv`
- `outputs/runs/<run_id>/tables/rf_model_cv_folds.csv`
- `outputs/runs/<run_id>/rasters/final_carbon_products/Carbon_CO2_2024.tif`
- `outputs/runs/<run_id>/rasters/final_carbon_products/Annual_Carbon_Sequestration_Rate.tif`
- `outputs/runs/<run_id>/maps/*.png`
- stratified summary tables you still need to generate:
- `carbon_summary_by_forest_type.csv`
- `carbon_summary_by_elevation.csv`
- `carbon_summary_by_district.csv`

### Future outputs

These do not yet exist as pipeline stages and should not be used until implemented.

- `projection_summary.csv`
- future carbon change rasters
- uncertainty summary tables
- novelty / extrapolation diagnostics
- scenario-specific maps and tables

## 4. Placeholder Map by Manuscript File

## File: `01_title_abstract.md`

| Placeholder | Fill From | Exact Source | Status | Notes |
|---|---|---|---|---|
| `[[national_biomass_carbon_total_mtc]]` | National historical total biomass carbon | `national_carbon_stock_summary.csv` | Blocked | Must only be filled after CRS/area fix and rerun |
| `[[national_biomass_carbon_interval]]` | Uncertainty interval for national biomass carbon total | uncertainty propagation output | Blocked | Not trustworthy until uncertainty workflow is finalized |
| `[[highest_density_forest_types_or_elevation_zones]]` | Highest-density ecological strata | `carbon_summary_by_forest_type.csv` and `carbon_summary_by_elevation.csv` | Blocked | These summary tables still need to be generated |
| `[[validation_headline_metrics]]` | Main spatial validation metrics | `validation_metrics_summary.csv` or final spatial CV table | Blocked | Must reflect spatial CV, not random CV |
| `[[major_ecological_strata]]` | Dominant carbon-rich strata | stratified summary tables | Blocked | Use forest type + elevation wording, not vague narrative |
| `[[direction_of_change]]` | Future projected direction | future scenario summary | Future | Remove if historical-only paper |
| `[[zones_or_forest_types]]` | Future-sensitive zones | future scenario summary | Future | Remove if historical-only paper |

## File: `03_methods.md`

These placeholders are methodological and should be filled from final design decisions, not result tables.

| Placeholder | Fill From | Exact Source | Status | Notes |
|---|---|---|---|---|
| `[[insert final description of NFI data provenance and access conditions]]` | Data governance note | actual NFI access details | Decision | State source, year, ownership, and any restrictions |
| `[[insert exact product name, version, and years used]]` | Biomass product metadata | final data provenance table | Decision | Include product version exactly |
| `[[insert DEM specification]]` | DEM metadata | final data provenance table | Decision | Include source, resolution, and version |
| `[[insert exact forest type and land-cover sources]]` | vector metadata | final data provenance table | Decision | Must match actual files used |
| `[[insert selected SSPs]]` | scenario design | final projection design | Future | Remove if historical-only |
| `[[insert selected time slices]]` | scenario design | final projection design | Future | Remove if historical-only |
| `[[insert disturbance dataset details]]` | disturbance data provenance | final disturbance workflow | Future | Remove if disturbance not included |
| `[[insert final CRS and grid definition]]` | geospatial design | corrected preprocessing specification | Blocked | Must be filled after CRS/area fix |
| `[[insert final mask source and rule]]` | forest mask design | final preprocessing rule | Decision | Must match actual implemented mask |
| `[[insert exact area computation rule]]` | area-accounting method | corrected area logic | Blocked | This must be precise and auditable |
| `[[insert final list]]` | predictor set | final model specification | Decision | Only include predictors actually used |
| `[[insert final set of candidate models]]` | model selection protocol | final model comparison document | Blocked | Must reflect actual compared models |
| `[[insert final metrics]]` | model selection metrics | final validation protocol | Blocked | Must match true metric definitions |
| `[[insert final ensemble method]]` | ensemble logic | final model specification | Blocked | Remove if final paper uses single best model |
| `[[insert final value and uncertainty treatment]]` | carbon conversion settings | final carbon conversion protocol | Decision | Include whether fixed or propagated |
| `[[insert final block definition and number of folds]]` | spatial CV design | final validation protocol | Blocked | This is one of the most important methods placeholders |
| `[[insert final metric set]]` | validation metrics | final validation protocol | Blocked | Must distinguish `R2` from correlation squared |
| `[[insert final implementation details]]` | uncertainty protocol | final uncertainty workflow | Blocked | If weak, simplify claims |
| `[[insert final trend method details]]` | NPP trend method | final NPP methods | Ready | Current code uses Theil-Sen + Mann-Kendall; fill only if retained |
| `[[insert final analysis logic]]` | climate sensitivity logic | final historical climate analysis | Future | Remove if not implemented |
| `[[insert selected SSPs and time windows]]` | future workflow | final projection design | Future | Remove if historical-only |
| `[[insert final extrapolation diagnostic method]]` | novelty diagnostics | final future workflow | Future | Remove if not implemented |

## File: `04_results.md`

| Placeholder | Fill From | Exact Source | Status | Notes |
|---|---|---|---|---|
| `[[national_biomass_carbon_total_mtc]]` | national total biomass carbon | `national_carbon_stock_summary.csv` | Blocked | Must be regenerated after CRS fix |
| `[[national_biomass_carbon_interval]]` | uncertainty interval | uncertainty summary table | Blocked | Not currently available as trustworthy output |
| `[[national_co2e_total_mtco2]]` | national CO2e total | `national_carbon_stock_summary.csv` | Blocked | Must be regenerated after CRS fix |
| `[[major_high_stock_regions]]` | top carbon regions | carbon map + stratified summaries | Blocked | Should come from map interpretation plus zonal summaries |
| `[[major_low_stock_regions_or_transition_zones]]` | lower-carbon regions | carbon map + zonal summaries | Blocked | Avoid subjective wording without supporting table |
| `[[dominant_forest_types_or_ecozones]]` | highest-density strata | forest type/elevation summary tables | Blocked | Generate supporting tables first |
| `[[lower_density_strata]]` | lower-density strata | stratified summary tables | Blocked | Generate supporting tables first |
| `[[highest_carbon_forest_types]]` | rank of forest types | `carbon_summary_by_forest_type.csv` | Blocked | Needed for ecological interpretation |
| `[[intermediate_types]]` | rank of forest types | `carbon_summary_by_forest_type.csv` | Blocked | Same as above |
| `[[lowest_types]]` | rank of forest types | `carbon_summary_by_forest_type.csv` | Blocked | Same as above |
| `[[peak_elevation_band]]` | strongest elevation band | `carbon_summary_by_elevation.csv` | Blocked | Needed for precise results wording |
| `[[forest_type_a]]` | named type | forest/elevation summary | Blocked | Choose from actual high-performing strata |
| `[[forest_type_b]]` | named type | forest/elevation summary | Blocked | Same |
| `[[elevation_range]]` | elevation range | forest/elevation summary | Blocked | Same |
| `[[forest_type_c]]` | named type | forest/elevation summary | Blocked | Same |
| `[[environmental_condition_or_zone]]` | low-carbon condition | zonal analysis | Blocked | Must be supported by results, not intuition |
| `[[specific type x elevation combinations]]` | joint high-stock strata | joint summary table | Blocked | You still need this table |
| `[[specific low-carbon combinations]]` | joint low-stock strata | joint summary table | Blocked | Same |
| `[[overall_validation_summary]]` | headline validation | final spatial CV summary | Blocked | Must come from spatial CV, not current validation |
| `[[best_performing_strata]]` | strong strata | validation by stratum | Blocked | Requires stratified spatial CV outputs |
| `[[weakest_strata]]` | weak strata | validation by stratum | Blocked | Same |
| `[[state whether high-biomass underprediction, low-biomass overprediction, or other bias occurred]]` | residual pattern | residual diagnostics | Blocked | Must come from actual residual analysis |
| `[[describe pattern]]` | residual or productivity pattern | residual diagnostics or NPP summaries | Blocked | Use exact output |
| `[[final NPP or productivity metric]]` | productivity variable used | final NPP methods/results | Ready | Likely MODIS NPP or Theil-Sen slope, depending on final analysis |
| `[[headline NPP trend summary]]` | national NPP summary | `national_average_npp.csv` plus slope summary | Partly Ready | National mean exists; ecological interpretation still needs analysis |
| `[[top drivers]]` | final important predictors | final interpretable model outputs | Blocked | Not available from current pipeline |
| `[[specific drivers if applicable]]` | nonlinear effects | partial effects / GAM or PDP outputs | Future | Only if interpretable outputs are produced |
| `[[describe one or two key ecological insights]]` | integrated interpretation | combined driver + stratified results | Blocked | Must be evidence-driven |
| `[[scenario names]]` | selected future scenarios | final projection workflow | Future | Remove if historical-only |
| `[[increase/decrease]]` | direction of future change | future scenario summary | Future | Remove if historical-only |
| `[[zones_or_forest_types]]` | future-sensitive strata | future scenario summary | Future | Remove if historical-only |
| `[[other zones]]` | contrasting future zones | future scenario summary | Future | Remove if historical-only |
| `[[high_uncertainty_zones]]` | uncertainty hotspots | future uncertainty maps/tables | Future | Remove if historical-only |
| `[[novel_climate_zones]]` | novelty hotspots | MESS or equivalent output | Future | Remove if historical-only |

## File: `05_discussion_conclusion.md`

These placeholders should be filled only after the Results placeholders are finalized.

| Placeholder | Fill From | Exact Source | Status | Notes |
|---|---|---|---|---|
| `[[low_stock_zones]]` | low-stock ecological zones | results Section 3.1-3.2 | Blocked | Should match result wording exactly |
| `[[high_carbon_types]]` | high-carbon forest types | results Section 3.2 | Blocked | Copy from finalized results |
| `[[low_carbon_types]]` | low-carbon forest types | results Section 3.2 | Blocked | Copy from finalized results |
| `[[key drivers]]` | major environmental controls | results Section 3.4 | Blocked | Copy from finalized results |

## 5. Current Fillable Items

These can be filled now or soon, subject to final scope choice:

- `[[insert final trend method details]]`
- `[[final NPP or productivity metric]]`

These are currently supported by implemented code:

- NPP trends are estimated using Theil-Sen slope and Mann-Kendall significance.
- The productivity variable is likely MODIS NPP unless you change the workflow.

## 6. Historical Paper Minimum Fill Set

If you decide on the historical paper route, the manuscript can be finalized once the following are completed:

- corrected area-accounting rerun
- national carbon summary rerun
- stratified summary tables by forest type and elevation
- spatial block CV outputs
- residual diagnostics
- NPP summary outputs
- final methods decisions for CRS, mask, predictors, and model selection

At that point, all historical placeholders can be filled and all future placeholders should be deleted.

## 7. Flagship Paper Additional Fill Set

Only keep the future-projection placeholders if all of the following exist:

- future climate pipeline
- scenario summary table
- future carbon maps
- uncertainty maps
- novelty / extrapolation diagnostic outputs
- clear discussion of projection assumptions

If not, delete those sections instead of filling them with weak narrative.

## 8. Suggested Next Files to Create

To make filling these easier, create:

- `manuscripts/citation_plan.md`
- `manuscripts/figure_caption_drafts.md`
- `manuscripts/table_shells.md`
- `review/model_selection_protocol.md`
- `review/validation_protocol.md`

## 9. Final Rule

Every placeholder should be filled from one of:

- a versioned output file
- a finalized protocol decision
- a documented scope decision

If it comes from memory, a rough impression, or an old note, do not use it.
