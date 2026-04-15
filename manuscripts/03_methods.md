# 03. Methods Draft

**Instructions**

- This draft is meant to be close to manuscript prose, but several parts still depend on final implementation choices.
- Replace all `[[placeholders]]` with actual specifications.
- Remove optional subsections if they are not used in the final paper.
- Do not leave any method described here unless it is truly implemented in the analysis.

## 2. Materials and Methods

### 2.1 Study Area

Bhutan is located in the eastern Himalaya between India and China and covers approximately 38,394 km2 [cite Bhutan geography]. The country spans an extreme elevational gradient, from subtropical foothills at roughly 150 m above sea level to alpine and nival environments exceeding 7,500 m, and this topographic structure drives strong climatic, ecological, and biogeographic variation over short spatial distances [cite Bhutan ecology] [cite Himalayan gradient reference]. Forests dominate the national landscape and remain central to both biodiversity conservation and climate mitigation policy, with national reporting indicating forest cover close to 70% in recent assessments [cite NFI] [cite Bhutan NDC]. The country's forests include subtropical broadleaf, warm broadleaf, cool broadleaf, blue pine, chir pine, fir, hemlock, spruce, and scrub-dominated formations, each associated with distinct elevational and climatic niches [cite forest types of Bhutan]. These characteristics make Bhutan an appropriate system for evaluating how carbon stocks vary across mountain ecological gradients and how reliably those patterns can be mapped at national scale.

### 2.2 Data Sources

#### 2.2.1 Inventory and reference data

Field-based reference information was derived from Bhutan's forest inventory data, including plot-level observations of aboveground biomass (AGB), belowground biomass (BGB), forest type, and spatial coordinates [[insert final description of NFI data provenance and access conditions]]. These plot data were used for validation and, where appropriate, for local calibration or ecological interpretation. We also used GEDI-derived biomass observations to provide an additional remotely sensed biomass reference layer for model development and comparison [cite GEDI].

#### 2.2.2 Biomass and productivity products

We used ESA biomass products for historical biomass representation at national scale [[insert exact product name, version, and years used]]. Productivity dynamics were characterized using MODIS net primary productivity (NPP) products and, where retained in the final workflow, Enhanced Vegetation Index (EVI) summaries or trends as additional indicators of vegetation condition and productivity [cite ESA biomass] [cite MODIS NPP] [cite MODIS EVI]. These products provided temporally explicit information for historical biomass patterning and climate-productivity interpretation.

#### 2.2.3 Topographic and land-cover covariates

Topographic predictors included elevation, slope, and aspect derived from the Shuttle Radar Topography Mission (SRTM) digital elevation model [[insert DEM specification]]. Land-cover and forest-type layers were used to define the forest mask, characterize ecological strata, and support interpretation of carbon patterns across the national landscape [[insert exact forest type and land-cover sources]]. These covariates were selected because they capture major controls on forest composition, energy balance, moisture availability, and accessibility, all of which are relevant to biomass structure in mountain systems.

#### 2.2.4 Climate and future scenario data

If the final paper includes future projections, downscaled CMIP6 climate layers were used to characterize future environmental conditions under [[insert selected SSPs]] for [[insert selected time slices]] [cite WorldClim CMIP6]. Historical climate descriptors and derived variables such as temperature, precipitation, and, where implemented, vapor pressure deficit or moisture-balance proxies were used to evaluate climate sensitivity and drive projection analysis.

#### 2.2.5 Disturbance and additional carbon pools

If included in the final workflow, disturbance layers derived from forest-loss and burned-area products were used to characterize historical disturbance patterns and to support interpretation of climate-sensitive risk [[insert disturbance dataset details]]. If the paper includes soil organic carbon, deadwood, or litter, these pools must be documented in separate subsections with explicit product descriptions, assumptions, and uncertainty treatment. If they are not fully implemented, they should not be described as core study components.

### 2.3 Data Preprocessing

All spatial datasets were harmonized to a common analysis framework before model fitting and summary generation. The first step was to define a canonical analysis grid and coordinate reference system (CRS) appropriate for area-correct national accounting [[insert final CRS and grid definition]]. Continuous raster predictors were aligned to this grid using resampling methods appropriate to the variable type, whereas categorical land-cover and forest-type data were resampled or rasterized using nearest-neighbor logic to preserve class identity. We explicitly distinguished between continuous and categorical inputs to avoid introducing artificial class mixtures into discrete ecological layers.

Forest analysis was restricted to a defined forest mask derived from [[insert final mask source and rule]]. This step ensured that biomass and carbon estimation focused on relevant land-cover classes and prevented non-forest areas from biasing ecological summaries or root-to-shoot conversion logic. Missing or no-data values were carried through the workflow explicitly, and only valid overlapping pixels were used for model fitting, projection, and summary calculations.

Because national carbon accounting depends critically on correct area computation, all national totals and area-weighted summaries were calculated using an area-valid grid framework rather than relying on geographic-degree pixel sizes. Pixel area was derived in a manner consistent with the final analysis CRS [[insert exact area computation rule]], and this corrected area was used throughout all stock and total calculations. Elevation bands, forest-type strata, and administrative summaries were then derived from the harmonized analysis layers to support ecological and management-relevant interpretation.

### 2.4 Biomass Modeling Framework

#### 2.4.1 Response variables

The primary response variable was aboveground biomass (AGB), estimated at national scale using a combination of remote-sensing biomass products and model-based prediction. Belowground biomass (BGB) was derived from AGB using forest-type-specific conversion factors, and biomass carbon was then estimated from the combined AGB and BGB pools using an established carbon fraction assumption [cite IPCC]. The main inference target of the paper is therefore biomass carbon rather than raw spectral response.

#### 2.4.2 Predictor variables

Predictor variables were selected to represent the dominant structural and environmental controls on biomass in Bhutan's mountain forests. These included spectral or remotely sensed vegetation indicators [[insert final list]], topographic variables (elevation, slope, aspect), forest-type or land-cover information, and, where retained, productivity indicators such as NPP or EVI. If climate-sensitive historical models are included, additional environmental descriptors may include temperature, precipitation, and related water-balance metrics. The final predictor set should be reported exactly as used in the implemented model.

#### 2.4.3 Candidate models

Rather than treating the final model as predetermined, we compared multiple candidate approaches [[insert final set of candidate models]]. These should include a simple baseline model, the currently implemented EVI-based short-horizon projection model if retained for benchmarking, and one or more machine-learning or semiparametric approaches such as Random Forest, gradient boosting, or generalized additive models. Candidate models were evaluated using a common validation design so that selection reflected predictive reliability and interpretability rather than convenience alone.

#### 2.4.4 Model selection protocol

The final model was selected using spatially independent validation and ecological interpretability as the main criteria. Specifically, models were compared using [[insert final metrics]], and performance was summarized both overall and by ecological stratum. This protocol allowed us to identify not only which model performed best in aggregate, but also whether any candidate approach systematically underperformed in specific forest types, elevation bands, or high-biomass conditions. The final model was then fit on the full training dataset and used to generate national-scale biomass predictions.

#### 2.4.5 Ensemble logic

If an ensemble approach is retained, the fusion strategy must be described as a principled procedure rather than an ad hoc weighted average. In the final version, ensemble weights should be derived from empirically evaluated performance, external benchmarking, or formally justified stacking logic [[insert final ensemble method]]. If the ensemble cannot be defended on those grounds, the paper should instead report results from the single best-performing and most interpretable model.

### 2.5 Belowground Biomass and Carbon Conversion

Belowground biomass was estimated from AGB using forest-type-specific root-to-shoot ratios derived from established carbon-accounting guidance [cite IPCC]. These ratios were assigned to spatially explicit forest-type strata, allowing BGB to vary according to ecological class rather than being represented by a single national constant. Total biomass carbon was then estimated as:

`C_biomass = (AGB + BGB) * CF`

where `CF` is the carbon fraction for dry biomass [[insert final value and uncertainty treatment]]. Carbon dioxide equivalent was computed as:

`CO2e = C_biomass * 44 / 12`

If uncertainty propagation is implemented, uncertainty in root-to-shoot ratios and carbon fraction should be described explicitly in this section rather than only in Results.

### 2.6 Validation Strategy

Model evaluation was designed to avoid inflated accuracy caused by spatial autocorrelation. Instead of relying solely on conventional random cross-validation, we used spatial block cross-validation, in which geographically proximate observations were grouped into spatially separated folds [[insert final block definition and number of folds]] [cite spatial CV]. This framework provides a more realistic estimate of how well the model generalizes to unsampled areas.

Performance was quantified using metrics that capture both error magnitude and systematic bias, including root mean squared error (RMSE), mean absolute error (MAE), bias or mean bias error, and a correctly defined measure of explained variance or predictive fit [[insert final metric set]]. Validation results were summarized not only nationally but also across forest types, elevation bands, and, where appropriate, biomass classes, so that high and low confidence zones could be identified explicitly.

Residual diagnostics were also used to evaluate where predictions were systematically biased. These diagnostics are especially important in biomass applications because high-biomass forests may be subject to underprediction, while low-biomass or ecotonal areas may exhibit different error structures. If additional independent validation was used, it should be described separately here.

### 2.7 Uncertainty Assessment

Uncertainty was quantified at multiple stages of the workflow [[insert final implementation details]]. At minimum, uncertainty should include predictive uncertainty from the biomass model and uncertainty introduced by biomass-to-carbon conversion. If the final flagship paper includes future projections, uncertainty should also incorporate scenario spread and, where feasible, model structural uncertainty. National totals and major stratified summaries should therefore be reported with intervals rather than as deterministic point values alone.

If Monte Carlo propagation or equivalent uncertainty sampling is implemented, this section should describe the distributions used for biomass prediction, root-to-shoot conversion, carbon fraction, and scenario spread. If full propagation is not implemented, the paper should state clearly which uncertainties are included and which are not.

### 2.8 Productivity and Climate Sensitivity Analysis

To move beyond purely descriptive mapping, we analyzed productivity and environmental controls on forest carbon patterns. NPP trends were estimated using robust trend methods [[insert final trend method details]], and productivity summaries were compared with biomass carbon distributions across ecological strata. If historical climate sensitivity analysis is retained, we further evaluated how biomass or biomass-related responses varied with environmental gradients such as temperature, precipitation, moisture availability, or related climate proxies [[insert final analysis logic]]. This section is intended to support ecological interpretation rather than to replace the main biomass estimation framework.

### 2.9 Future Projection Framework

This section should only appear in the final paper if the future projection workflow is genuinely complete. In that case, historical model relationships were transferred to future climate surfaces under selected CMIP6 scenarios [[insert selected SSPs and time windows]], and projections were summarized across ecological strata and districts. To prevent overconfident interpretation, projection reliability was evaluated using climate novelty diagnostics such as [[insert final extrapolation diagnostic method]], and projected changes were interpreted jointly with their associated uncertainty.

If this future framework is not fully implemented, the entire subsection should be removed and the paper should be presented as a historical assessment rather than as a national future projection study.

### 2.10 Statistical Summaries and Mapping

Final outputs were summarized nationally and by forest type, elevation band, district, and, where relevant, protected-status class. Figures and tables were generated directly from the reproducible workflow so that all major manuscript outputs could be traced to versioned analysis products. This output strategy was designed to support both scientific transparency and manuscript reproducibility.
