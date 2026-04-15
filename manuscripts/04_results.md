# 04. Results Draft

**Instructions**

- This file is intentionally written as a results-writing shell with prose structure and exact insertion points.
- Replace each `[[placeholder]]` with actual outputs from the finalized analysis.
- Remove sections that are not supported by implemented analyses.
- Do not invent numerical values during drafting.

## 3. Results

### 3.1 National Baseline of Forest Biomass Carbon

Bhutan's forest biomass carbon was spatially heterogeneous, with marked variation across both topographic and ecological space. The national total biomass carbon stock was estimated at [[national_biomass_carbon_total_mtc]] Mt C ([[national_biomass_carbon_interval]]), equivalent to [[national_co2e_total_mtco2]] Mt CO2e. Carbon-rich areas were concentrated in [[major_high_stock_regions]], whereas relatively lower stocks occurred in [[major_low_stock_regions_or_transition_zones]]. These broad national patterns indicate that forest carbon in Bhutan is not evenly distributed across the landscape, but instead reflects strong ecological organization associated with forest composition, elevation, and environmental gradients.

The national maps further revealed that the highest AGB and biomass carbon densities were associated with [[dominant_forest_types_or_ecozones]], while lower-density zones were associated with [[lower_density_strata]]. The BGB component followed the overall spatial structure of AGB, but its relative contribution varied according to the forest-type-specific root-to-shoot conversion scheme. Together, these results establish a strong spatial baseline for interpreting carbon storage in Bhutan's forests and provide the national context for the stratified analyses that follow.

**Figure references**

- Figure 1. Study area and ecological context
- Figure 2. National maps of AGB, BGB, and biomass carbon

**Table references**

- Table 2. National stock estimates and uncertainty

### 3.2 Carbon Variation Across Forest Types and Elevation Bands

Biomass carbon differed substantially across Bhutan's forest types. Mean carbon density was highest in [[highest_carbon_forest_types]], intermediate in [[intermediate_types]], and lowest in [[lowest_types]]. These contrasts were ecologically meaningful rather than merely cartographic, indicating that forest composition is a major determinant of carbon storage capacity in Bhutan's mountain landscape. The magnitude of these differences remained evident when national totals were disaggregated by both mean density and total stock contribution.

Elevation also exerted a strong influence on carbon distribution. Biomass carbon peaked in [[peak_elevation_band]] and declined toward both lower and higher ends of the elevation gradient, although the shape and strength of this relationship varied among forest types. In particular, [[forest_type_a]] and [[forest_type_b]] maintained relatively high carbon densities within [[elevation_range]], whereas [[forest_type_c]] showed reduced stocks under [[environmental_condition_or_zone]]. These patterns support the interpretation that carbon storage in Bhutan is shaped by interacting topographic and ecological controls rather than by a simple monotonic elevational trend.

When forest type and elevation were considered jointly, the highest carbon concentrations occurred in [[specific type x elevation combinations]], while the lowest occurred in [[specific low-carbon combinations]]. This joint structure is important because it shows that national carbon estimates conceal substantial ecological heterogeneity. The results therefore support the need for ecologically stratified analysis rather than interpretation based on national means alone.

**Figure references**

- Figure 3. Biomass carbon across elevation bands
- Figure 4. Biomass carbon across forest types

**Table references**

- Table 3. Stratified carbon summaries by forest type and elevation

### 3.3 Model Performance and Spatial Reliability

Model performance under spatially independent validation was [[overall_validation_summary]]. This level of performance indicates that the final framework was able to recover broad biomass carbon patterns at national scale, but predictive reliability was not spatially uniform. Error magnitude and bias varied across ecological strata, with stronger performance in [[best_performing_strata]] and weaker performance in [[weakest_strata]]. These differences are critical to interpretation because they show where the maps are most reliable and where they should be used more cautiously.

Observed-versus-predicted comparisons showed that the model captured the central gradient in biomass variation, although residual analysis indicated [[state whether high-biomass underprediction, low-biomass overprediction, or other bias occurred]]. This pattern is especially important for mountain forest carbon applications because errors concentrated in high-density forests can disproportionately affect national totals and ecological conclusions. Residual stratification by forest type and elevation further suggested that [[describe pattern]], reinforcing the need to report predictive performance by ecological zone rather than as a single national score.

Taken together, the validation results demonstrate that the final model is informative at national scale but also that reliability is conditional on ecological setting. This finding strengthens the manuscript by turning validation into a substantive result rather than a technical footnote: model uncertainty is itself spatially structured and therefore part of the ecological interpretation.

**Figure references**

- Figure 5. Observed versus predicted biomass
- Figure 6. Residual or bias structure across strata

**Table references**

- Table 4. Validation metrics overall and by stratum

### 3.4 Productivity and Environmental Controls

Productivity patterns, as represented by [[final NPP or productivity metric]], were spatially associated with the observed structure of biomass carbon. Areas with sustained or increasing productivity tended to coincide with [[describe pattern]], whereas weaker or declining productivity signals were more common in [[describe pattern]]. National trend analysis showed [[headline NPP trend summary]], but the spatial trend map indicated substantial local variation rather than a uniform national response.

Environmental interpretation of the final model showed that biomass carbon was most strongly related to [[top drivers]], with marked nonlinearity or threshold behavior in relation to [[specific drivers if applicable]]. These relationships help explain why carbon stocks were concentrated in some forest type and elevation combinations but not others. In particular, [[describe one or two key ecological insights]], suggesting that climate, topography, and vegetation productivity interact to structure carbon storage in Bhutan's forests.

If the final model includes interpretable partial effects or variable-importance summaries, those results should be presented here as evidence that the paper contributes ecological explanation rather than only map production. This section should therefore connect the statistical model back to the broader scientific question of how mountain forest carbon is shaped by environment and productivity.

**Figure references**

- Figure 7. National NPP trends
- Figure 8. Environmental driver or partial-effect plots

### 3.5 Climate Sensitivity and Future Trajectories

**Remove this section entirely if the future workflow is not fully implemented.**

Future climate scenario analysis indicated that projected carbon change was spatially heterogeneous across Bhutan. Under [[scenario names]], the strongest projected [[increase/decrease]] occurred in [[zones_or_forest_types]], whereas [[other zones]] exhibited more moderate change or greater inter-scenario divergence. These results suggest that Bhutan's forests are unlikely to respond uniformly to future climatic change and that ecological sensitivity is mediated by both forest type and elevation.

Projection uncertainty was not uniform across the country. Uncertainty widths were largest in [[high_uncertainty_zones]], and novelty diagnostics identified [[novel_climate_zones]] as areas where future conditions extended beyond the historical environmental domain used for model fitting. This distinction is important because it separates relatively robust projected responses from projections that are more speculative due to environmental extrapolation.

The combined future results therefore indicate both ecological risk and epistemic limits. Some parts of Bhutan's forest system appear consistently vulnerable or responsive across scenarios, whereas others remain highly uncertain because of model transfer assumptions, scenario spread, or novel climate conditions. These findings should be reported conservatively and interpreted jointly with the uncertainty maps rather than as deterministic forecasts.

**Figure references**

- Figure 9. Future carbon change under selected scenarios
- Figure 10. Projection uncertainty and climate novelty

**Table references**

- Table 5. Scenario-specific projected carbon summaries

## Result-Writing Checklist

- Insert national totals only after the area-accounting fix is complete.
- Insert validation metrics only after spatial CV is finalized.
- Report uncertainty with all major totals.
- Keep ecological interpretation in Results, but reserve broader explanation for Discussion.
- If future modules remain weak, delete Section 3.5 rather than leaving it half-supported.
