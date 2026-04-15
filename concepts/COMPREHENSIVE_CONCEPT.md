# Forest Carbon Modeling for Bhutan — Comprehensive Concept Document

## 🧭 Project Title

**National-Scale Climate-Driven Projections of Forest and Soil Carbon Stocks (AGB, BGB, SOC) in Bhutan using Remote Sensing, Machine Learning, and Bayesian Spatio-Temporal Modeling (2014–2100)**

---

## 1. Project Overview & Strategic Context

### 1.1 Objective

Develop a complete, publication-ready workflow for estimating and projecting forest carbon stocks (Aboveground Biomass, Belowground Biomass, and Soil Organic Carbon), sequestration rates, and productivity trends across Bhutan using multi-temporal remote sensing data, field validation, and CMIP6 climate scenarios.

### 1.2 National & International Policy Context

Bhutan is one of the few carbon-negative nations globally, maintaining this status through a constitutional mandate to preserve at least **60% forest cover in perpetuity** and a development philosophy centered on Gross National Happiness (GNH). The nation spends approximately **3.2% of GDP on climate and biodiversity** — among the highest rates globally.

Key policy frameworks this research directly supports:
- **13th Five-Year Plan (2024–2029)** and transition to a high-income economy by 2034
- **Third Nationally Determined Contribution (NDC 3.0)**: reaffirms forest and land-based sinks will exceed national emissions through 2035
- **REDD+** results-based payments under UNFCCC, requiring transparent MRV and results expressed in tonnes CO₂e
- **Article 6 of the Paris Agreement** for international carbon finance engagement
- **10X National Economic Vision 2050**

### 1.3 Research Questions

1. What is the current spatial distribution and total stock of AGB, BGB, and SOC across Bhutan's forest types and elevation bands?
2. How sensitive are these carbon pools to observed climate variability (2014–2024)?
3. How will carbon stocks change under CMIP6 SSP1-2.6, SSP2-4.5, and SSP5-8.5 scenarios at 2030, 2050, and 2100 horizons?
4. What are the dominant sources of uncertainty (climate ensemble spread, model structure, observation error) and how do they vary by forest type and elevation?
5. How do disturbance regimes (fire, forest loss) modify projected carbon trajectories?

---

## 2. Study Area: Bhutan

### 2.1 Geographic Setting

- **Location:** Eastern Himalayas, between India and China
- **Area:** ~38,394 km²
- **Elevation range:** ~150 m (foothills) to >7,500 m (high Himalayas)
- **Topography:** Extreme relief; biomass and SOC density strongly elevation-dependent

### 2.2 Forest Cover & Carbon Baseline (2nd NFI, 2021–2022)

| Metric | 2016 | 2022 | Change |
|---|---|---|---|
| Forest cover | 71.34% | 69.71% | −1.63 pp |
| Forest area | ~2.73 M ha | ~2.68 M ha | −1.8% |
| Tree density | 280 trees/ha | 377 trees/ha | +34.6% |
| Total growing stock | 944 M m³ | 759 M m³ | −19.6% |

The discrepancy between increasing tree density and decreasing growing stock indicates a **regeneration-heavy forest structure**: 72% of trees currently have DBH between 10–30 cm, implying high future sequestration potential if climatic stressors do not truncate maturation.

### 2.3 National Carbon Stock Summary

| Carbon Pool | Stock (Mt C) | Forest Density (t C/ha) | Relative Contribution |
|---|---|---|---|
| Aboveground Biomass (AGB) | 246.00 | 91.91 | 47% |
| Soil Organic Carbon (SOC) | 182.33 | 68.12 | 35% |
| Belowground Biomass (BGB) | 67.00 | 25.17 | 13% |
| Litter | 20.00 | 7.37 | 4% |
| Dead Wood | 8.00 | 3.16 | 1% |
| **Total Forest Carbon** | **523.87** | **195.73** | **100%** |

Annual carbon sequestration via AGB accumulation: **~11 Mt CO₂/year**.

### 2.4 Forest Type Stratification

| Forest Type | Area % of Forest | Carbon Density (t/ha) | AGB C Density (t/ha) | SOC Density (t/ha) |
|---|---|---|---|---|
| Hemlock (*Tsuga dumosa*) | — | 263.21 | 124.63 | Variable |
| Fir (*Abies densa*) | — | — | 109.91 | 95.40 |
| Spruce | — | — | 104.54 | Variable |
| Cool Broadleaved | 28.18% | — | 68.39 | Variable |
| Chir Pine | — | 95.47 | 44.13 | Variable |
| **Broadleaved (combined)** | 67.99% | 188.68 | — | — |
| **Coniferous (combined)** | 32.01% | 210.08 | — | — |

Broadleaved forests sequester carbon faster (~4.4 t C/ha/year) than coniferous stands.

### 2.5 Elevation–Carbon Relationships

- **AGB density peaks:** 2,000–3,000 m.a.s.l. (163.07 t/ha)
- **SOC density peaks:** 3,000–4,000 m.a.s.l. (temperature-inhibited microbial decomposition)
- **Timberline:** 3,400–4,000 m.a.s.l. (Fir-dominated, highly climate-sensitive)

### 2.6 Climate & Disturbance

- **Precipitation:** 2,500–5,000+ mm/year (monsoon-driven)
- **Forest fires (2001–2024):** 3.6 kha tree cover lost to fire; significant driver of primary forest loss
- **Drought stress:** Emerging threat; increases root-to-shoot ratio as trees allocate biomass belowground

---

## 3. Data Sources & Specifications

### 3.1 Remote Sensing Data

| Dataset | Resolution | Temporal Coverage | Purpose |
|---|---|---|---|
| **ESA CCI Biomass** | 100m → 500m/250m | 2014, 2020; annual 2015–2022 | AGB baseline, change detection, interannual variability |
| **GEDI L2B / L4A v2** | 25m footprint | 2019–2023 | Canopy height, biomass density (RH metrics), validation |
| **Sentinel-2** (B4, B5, B6, B7, B8) | 10m → 500m | 2014–2024 | NDVI, Red-Edge NDVI, spectral predictors |
| **MODIS EVI** (MOD13Q1) | 250m → 500m | 2014–2024 | Productivity trends, AGB projection driver |
| **MODIS NPP** (MOD17A3HGF) | 500m | 2014–2024 | Net Primary Productivity time series |
| **SRTM DEM** | 30m → 500m | Static | Elevation, slope, aspect |
| **Hansen Global Forest Change** | 30m | 2001–2023 | Historical forest loss/loss-year |
| **MODIS MCD64A1 Burned Area** | 500m | 2001–present | Fire disturbance baseline |
| **ESA WorldCover** | 10m | 2020, 2021 | High-resolution land cover for ensemble |

### 3.2 Ancillary & Field Data

| Dataset | Description |
|---|---|
| **LCMP 2016** | Land Cover Mapping Project — forest type classification |
| **Protected Areas** | Spatial boundaries for conservation analysis |
| **Dzongkhag Boundaries** | Administrative units for district-level reporting |
| **NFI Plot Data** | National Forest Inventory (2nd NFI): lat/lon, AGB_observed, BGB_observed, forest type, DBH |
| **SoilGrids 2.0** | Global SOC at 250m with uncertainty; depth layers: 0–5, 5–15, 15–30, 30–60, 60–100, 100–200 cm |

### 3.3 Climate Data

| Dataset | Resolution | Variables | Purpose |
|---|---|---|---|
| **WorldClim CMIP6** | ~1 km | Temperature, precipitation (bias-corrected) | Historical baseline + future SSPs |
| **CHELSA** | ~1 km | Temperature, precipitation, with orographic correction | Alternative high-resolution climate |
| **BhutanBioClims** | 250m | Temperature, precipitation | National downscaled bioclimatic variables |
| **ERA5 / ERA5-Land** | ~9 km / ~11 km | Temperature, humidity, wind, radiation | PET/VPD computation, fire weather indices |
| **NEX-GDDP-CMIP6** | ~25 km | Temperature, precipitation, humidity, wind | Mechanistic constraint variables |

### 3.4 Shared Socioeconomic Pathways (SSPs)

| Scenario | Description | Use |
|---|---|---|
| **SSP1-2.6** | Sustainability pathway — low emissions, strong conservation | Stabilizer scenario |
| **SSP2-4.5** | Middle-of-the-road — moderate emissions | Central projection |
| **SSP5-8.5** | Fossil-fueled development — high emissions | Extreme stress test |

### 3.5 Standard Time Windows for Projections

- **Baseline:** 2014–2024 (historical)
- **Near-future:** 2030 (2021–2040 average)
- **Mid-future:** 2050 (2041–2060 average)
- **Far-future:** 2100 (2081–2100 average)

---

## 4. Directory Structure

```
E:\forest_carbon_modelling_climate_change_scenarios\
├── config/
│   └── scenarios.yaml              # All paths, constants, column mappings
├── data/
│   ├── shapefiles/                 # Bhutan boundary, LCMP 2016, Protected Areas, Dzongkhag
│   ├── rasters/                    # All GeoTIFFs (AGB, EVI, NPP, DEM, SOC, etc.)
│   │   ├── Topography/             # DEM, slope, aspect
│   │   └── NPP_2014-2024/          # Annual NPP rasters
│   ├── tables/
│   │   ├── GEDI_L2B/               # GEDI biomass footprints
│   │   └── NFI_Field_Data/         # NFI plot measurements
│   └── intermediate/               # Temporary processing outputs
├── concepts/                       # Project concept documents
├── scripts/                        # Legacy GEE, R, and PowerShell scripts (reference)
├── src/
│   └── forest_carbon/              # Python package
│       ├── cli.py                  # CLI entry point
│       ├── config.py               # Configuration loading
│       ├── pipeline_runner.py      # Pipeline orchestration
│       ├── checks.py               # Preflight, smoke, sanity checks
│       ├── metrics.py              # Validation metrics
│       ├── raster_utils.py         # Raster I/O utilities
│       ├── vector_utils.py         # Vector processing utilities
│       ├── downloads.py            # Data download utilities
│       ├── gee_exports.py          # GEE export management
│       ├── plots.py                # Visualization utilities
│       ├── constants.py            # Pipeline constants
│       ├── manifest.py             # Output manifest management
│       ├── logging_utils.py        # Logging configuration
│       ├── runtime.py              # Run context management
│       └── pipelines/
│           ├── agb_projection.py   # Stage 1: AGB projection to 2024
│           ├── bgb_estimation.py   # Stage 2: BGB estimation via root-shoot ratios
│           ├── ensemble_agb.py     # Stage 3: Ensemble AGB at 100m
│           ├── carbon_stock.py     # Stage 4: Carbon & CO₂ estimation
│           ├── npp_trends.py       # Stage 5: NPP trend analysis
│           ├── validation.py       # Stage 6: Model validation
│           ├── soc_modeling.py     # [TODO] Soil organic carbon modeling
│           ├── climate_projection.py # [TODO] CMIP6-driven projections
│           └── uncertainty.py      # [TODO] Monte Carlo & variance decomposition
├── tests/                          # Unit and integration tests
├── outputs/
│   ├── runs/                       # Versioned outputs: <timestamp>_<git-hash>/
│   └── OUTPUT_MANIFEST.csv         # Latest run manifest
└── pyproject.toml                  # Package configuration
```

---

## 5. Methodology Workflow

### Phase 1: Data Preprocessing & Quality Control

1. **Spatial Harmonization:** Resample all datasets to consistent resolution (500m for MODIS-scale analysis; 100m/250m for ensemble); WGS84 / UTM Zone 46N projection
2. **Cloud Masking:** Apply QA bands for Sentinel-2 and MODIS data
3. **Outlier Detection:** Statistical filtering for extreme values (>3σ from mean)
4. **Gap Filling:** Temporal interpolation for missing data points
5. **Raster Alignment:** Ensure all rasters share identical extent, CRS, resolution, and nodata values

### Phase 2: Baseline Biomass Estimation & Projection

#### 2.1 AGB Estimation (2014, 2020)

Direct extraction from ESA CCI Biomass rasters, masked to forest areas (LCMP 2016 `CLASS == "Forests"`). Local calibration using NFI plot data where available.

#### 2.2 AGB Projection (2024)

Time-series forecasting using EVI trends:

```
ΔEVI_2020-2024 = EVI_2024 - EVI_2020
AGB_2024 = AGB_2020 + (ΔEVI × α)
```

where **α** = regression coefficient from the AGB~EVI relationship calibrated across all forest pixels.

#### 2.3 BGB Estimation

Using IPCC Tier 1 root-to-shoot ratios stratified by forest type:

| Forest Type | Root-Shoot Ratio |
|---|---|
| Subtropical Broadleaf Forests | 0.24 |
| Warm Broadleaf Forests | 0.20 |
| Mixed Conifer Forests | 0.22 |
| Fir and Cool Broadleaf Forests | 0.25 |
| Broadleaf | 0.20 |
| Bluepine | 0.22 |
| Chirpine | 0.24 |
| Mixed conifer | 0.22 |
| Fir | 0.25 |

```
BGB = AGB × RSR(forest_type)
```

#### 2.4 Ensemble AGB at 100m

Random Forest model trained on:
- **Targets:** GEDI L2B AGB observations
- **Predictors:** Sentinel-2 NDVI, Red-Edge NDVI, SRTM DEM, slope, aspect, ESA WorldCover classes
- **Output:** `AGB_Ensemble_100m.tif` with associated uncertainty (out-of-bag error)

### Phase 3: Carbon Accounting

#### 3.1 Carbon Stock Calculation

```
C_total (tC/ha) = CF × (AGB + BGB)
CO₂_equivalent (tCO₂/ha) = C_total × 3.67
```

- **Carbon fraction (CF):** 0.47 (IPCC default; sensitivity range: 0.45–0.50)
- **CO₂ conversion factor:** 3.67 (= 44/12)

#### 3.2 Sequestration Rate

```
Sequestration (tC/ha/year) = (C_2024 - C_2014) / (2024 - 2014)
```

#### 3.3 Carbon Density Mapping

Spatial distribution maps stratified by:
- Forest type (LCMP 2016)
- Elevation band (<1000m, 1000–2000m, 2000–3000m, 3000–4000m, >4000m)
- Administrative unit (Dzongkhag)

### Phase 4: Soil Organic Carbon (SOC) Modeling

#### 4.1 Baseline SOC from SoilGrids 2.0

SoilGrids 2.0 provides SOC at 250m resolution with quantified uncertainty across six standard depth layers (0–5, 5–15, 15–30, 30–60, 60–100, 100–200 cm).

**Depth harmonization for topsoil (0–30 cm):**

```
SOC_0-30 = (SOC_0-5 × 1 + SOC_5-15 × 2 + SOC_15-30 × 3) / 6
```

**Aggregation to 0–100 cm:** Sum of all layers converted to t C/ha.

#### 4.2 RothC Model for SOC Projection

The Rothamsted Carbon Model (RothC) simulates monthly SOC turnover in non-waterlogged topsoils (0–30 cm), accounting for temperature, moisture, soil texture, and plant cover effects on decomposition.

**SOC pools:** DPM (Decomposable Plant Material), RPM (Resistant Plant Material), BIO (Microbial Biomass), HUM (Humified Organic Matter), IOM (Inert Organic Matter).

**Key inputs:**
- **Carbon inputs (C_in):** Estimated from AGB increment + forest type-specific productivity parameters from NFI
- **Initialization:** Spin-up to equilibrium under baseline climate, with IOM calculated via regression
- **Climate drivers:** Monthly temperature, precipitation, PET (Hargreaves–Samani method)
- **Soil properties:** Clay content, bulk density (from SoilGrids)

**Sensitivity experiments:**

| Experiment | Description |
|---|---|
| **SOC-SENS-1** | Q10 temperature sensitivity: run with Q10 = 1.5, 2.0, 2.5 |
| **SOC-SENS-2** | Carbon input uncertainty: ±20–30% by forest type |
| **SOC-OUT-1** | SOC turnover time distribution by elevation band |

### Phase 5: Climate–Carbon Sensitivity & Future Projections

#### 5.1 Space-for-Time Substitution Validation

**Experiment SFT-1 (Panel Anomaly Test):**

1. Aggregate ESA annual AGB (2015–2022) to stable forest strata (forest type × elevation band × district)
2. Compute annual AGB anomalies relative to 2015–2022 mean
3. Compute matching annual climate anomalies (temperature, precipitation, PET, water balance) using ERA5
4. Fit within-stratum panel model (fixed-effect regression or GAM) of AGB anomaly vs climate anomaly
5. Compare direction and magnitude of temporal sensitivities to spatial-gradient sensitivities from the cross-sectional model

This provides a **falsifiable check** on the space-for-time assumption, not a proof of stationarity.

#### 5.2 Mechanistic Climate Constraints

Beyond raw temperature and precipitation, the model includes:

**Vapor Pressure Deficit (VPD):**
```
VPD = es(T) - ea
es(T) = 0.6108 × exp(17.27 × T / (T + 237.3))  [kPa]
ea = es(T) × RH / 100
```

**Climatic Water Balance (P − PET):**
PET computed via Hargreaves–Samani (temperature-based):
```
PET = 0.0023 × Ra × (T_mean + 17.8) × (T_max - T_min)^0.5  [mm/day]
```

**Climatic Water Deficit (CWD):**
```
CWD = PET - AET  (or simplified: CWD ≈ PET - P when AET unavailable)
```

#### 5.3 Primary Projection Model

**Primary: Hierarchical GAM (Generalized Additive Model)**
- Outcome: log(AGB + 1) or AGB with appropriate variance structure
- Fixed effects: smooth functions of temperature, precipitation, VPD/water balance, topography
- Random effects: forest type and/or ecozone random intercepts; optionally random slopes

**Alternative A: Gradient Boosted Trees / BRT** (prediction-focused)
**Alternative B: Bayesian Hierarchical Model (INLA-SPDE)** (explicit uncertainty with partial pooling)

#### 5.4 Novel Climate Detection & Nonstationarity

**Multivariate Environmental Similarity Surface (MESS):**
For each SSP/time window, compute MESS maps to flag where future climate covariate combinations fall outside the training envelope. Predictions in novel climate space receive expanded uncertainty intervals.

**Structural Uncertainty Experiment:**
- **Model set Full:** temperature, precipitation, seasonality, PET-based dryness, disturbance covariates
- **Model set Reduced:** temperature and precipitation only
- Map pixel-level divergence in projected AGB change; quantify by elevation band and forest type

#### 5.5 Disturbance Integration

**DIST-1 (Historical Baseline):**
Estimate disturbance probability by ecozone from:
- Hansen GFC forest loss frequency (2001–2023)
- MODIS MCD64A1 burned area frequency (2001–present)

**DIST-2 (Climate-Amplified Disturbance):**
Scale baseline disturbance probability using Fire Weather Index (FWI) from Copernicus or ERA5-based Canadian FWI system. Link historical burned area occurrence to baseline FWI/dryness proxy; apply fitted relationship to future scenario climate for probabilistic fire risk surfaces.

Carbon loss from disturbance is reported **separately** from climate-driven growth responses.

#### 5.6 Dead Wood & Litter Pools

**Option B (Recommended): Tier 1 / Tier 2 IPCC Inclusion**
Include deadwood and litter using IPCC default approaches or NFI-derived per-forest-type densities applied spatially. This aligns with Bhutan's FREL/FRL which explicitly includes these pools.

NFI-reported national means:
- Litter: 20.00 Mt C (7.37 t C/ha, 4%)
- Dead Wood: 8.00 Mt C (3.16 t C/ha, 1%)

### Phase 6: Validation & Accuracy Assessment

#### 6.1 Cross-Validation Design

**Primary: Spatial Block Cross-Validation**
- Use `blockCV`-style spatially separated folds to avoid inflated accuracy from spatial autocorrelation
- Stratify by forest type, elevation zone, and management status

#### 6.2 Statistical Metrics (reported overall + by strata)

| Metric | Purpose |
|---|---|
| RMSE | Overall prediction error |
| MAE | Robust error measure |
| R² | Explained variance |
| MBE | Systematic bias |
| Concordance Correlation Coefficient | Agreement (not used alone) |
| 90% / 95% Interval Coverage Probability | Uncertainty calibration |

#### 6.3 Validation Tiers

| Tier | Description |
|---|---|
| **Tier A** | Consistency check: modeled SOC vs SoilGrids baseline |
| **Tier B** | External plausibility: RothC turnover rates vs published elevation-gradient studies |
| **Tier C** | Field resampling along elevation transect (optional, best practice) |

#### 6.4 Stratified Validation

- By forest type (Broadleaf, Conifer, sub-types)
- By elevation band (<1000m, 1000–2000m, 2000–3000m, 3000–4000m, >4000m)
- By AGB class (including >150 Mg/ha high-biomass class)
- By management status (Protected Areas, Community Forests, non-managed)

### Phase 7: Uncertainty Propagation & Variance Decomposition

#### 7.1 Monte Carlo Framework

For each pixel (or modeling unit), iteration *m*:

```
AGB^(m) ~ D_AGB(ŷ, σ_EO, σ_ML)
R^(m) ~ D_R(forest_type, AGB_class)    [conditional on sampled AGB]
SOC^(m) ~ D_SOC(μ, q_0.05, q_0.95)     [from SoilGrids quantiles]
CF^(m) ~ Uniform(0.45, 0.50)           [carbon fraction sensitivity]

C_AGB^(m) = AGB^(m) × CF^(m)
BGB^(m) = AGB^(m) × R^(m)
C_BGB^(m) = BGB^(m) × CF^(m)
C_Total^(m) = C_AGB^(m) + C_BGB^(m) + SOC^(m) + C_litter^(m) + C_deadwood^(m)
CO₂e^(m) = C_Total^(m) × 3.67
```

**Design choices:**
- Monte Carlo draws: 1,000–5,000 per climate model per scenario (justify by quantile convergence)
- Spatial block bootstrap for spatially correlated error (not independent pixel sampling)
- Conditional dependence: R depends on sampled AGB class

#### 7.2 Variance Decomposition (Sobol Indices)

Factor grouping for global sensitivity analysis:

| Factor Group | Components |
|---|---|
| Climate ensemble | GCM × SSP × time slice |
| Biomass model structure | Full vs Reduced predictor sets; algorithm family |
| Biomass observation | ESA per-pixel SD; GEDI footprint SE |
| SOC uncertainty | SoilGrids quantiles; RothC parameter sets |
| Conversion parameters | Carbon fraction; root:shoot distributions |

Report:
- Variance fraction attributable to each factor by elevation band and forest type
- Where uncertainty is dominated by climate spread vs ecological parameterization

---

## 6. Output Specifications

### 6.1 Maps (PNG, 500 dpi, A4 landscape)

**Required elements:**
- North arrow, scale bar, legend, coordinate grid
- Title, data source attribution
- Colorblind-friendly palettes (viridis, plasma for continuous; ColorBrewer for categorical)
- Consistent styling across all map series

**Map series:**
1. AGB density (2014, 2020, 2024, Ensemble 100m)
2. BGB density (2014, 2020, 2024)
3. Carbon stock (2014, 2020, 2024)
4. CO₂ equivalent (2014, 2020, 2024)
5. Sequestration rate (tC/ha/year)
6. SOC stock (0–30 cm, 0–100 cm)
7. NPP trend (Theil-Sen slope, Mann-Kendall significance)
8. Projected AGB change (2030, 2050, 2100 × 3 SSPs)
9. Projected SOC change (2030, 2050, 2100 × 3 SSPs)
10. Uncertainty maps (90% CI width, MESS novelty)
11. Disturbance risk (historical + climate-amplified)

### 6.2 Raster Outputs (GeoTIFF)

- **Compression:** LZW compression
- **Metadata:** Complete spatial reference, data source, processing date
- **Naming:** `YYYY_VariableName_Resolution_ProcessingLevel.tif`

### 6.3 Tabular Outputs (CSV)

| File | Content |
|---|---|
| `carbon_summary_by_forest_type.csv` | AGB, BGB, SOC, CO₂ by forest type |
| `carbon_summary_by_elevation.csv` | AGB, BGB, SOC, CO₂ by elevation band |
| `carbon_summary_by_district.csv` | AGB, BGB, SOC, CO₂ by Dzongkhag |
| `validation_metrics.csv` | RMSE, MAE, R², MBE, coverage by stratum |
| `npp_trends.csv` | Theil-Sen slope, Mann-Kendall p-value per pixel |
| `uncertainty_decomposition.csv` | Sobol indices by factor group |
| `projection_summary.csv` | Projected stocks under all SSP/time/model combinations |

### 6.4 Statistical Plots (PNG)

- Observed vs. Predicted AGB scatterplot with 1:1 line and confidence bands
- NPP time series with Theil-Sen trend line
- Carbon stock bar charts by forest type
- Elevation–carbon density profiles
- Uncertainty decomposition pie/stacked bar charts
- SSP scenario comparison line plots (2030, 2050, 2100)

---

## 7. Visualization & Cartographic Standards

### 7.1 Map Design

- **Typography:** Arial/Helvetica, minimum 8 pt
- **Color accessibility:** Colorblind-friendly palettes with sufficient contrast
- **Coordinate systems:** UTM Zone 46N for detailed analysis; WGS84 for overview maps
- **Scale:** Level of detail appropriate to map scale

### 7.2 Statistical Plots

- **Error representation:** Standard deviation bands, confidence intervals
- **Trend lines:** Robust regression with uncertainty quantification
- **Axis formatting:** Scientific notation for large numbers, proper units
- **Figure sizing:** Publication-ready (single-column: 8.5 cm width; double-column: 17.5 cm)

---

## 8. Scientific Constants & Conversion Factors

| Constant | Value | Source |
|---|---|---|
| Carbon fraction (CF) | 0.47 (range: 0.45–0.50) | IPCC 2006 GL |
| CO₂ conversion factor | 3.67 (= 44/12) | Molecular weight ratio |
| Base year | 2014 | Study design |
| Projection base year | 2020 | ESA CCI availability |
| Target year (historical) | 2024 | Current epoch |
| Projection horizons | 2030, 2050, 2100 | CMIP6 standard periods |

---

## 9. Script Generation Requirements

### 9.1 Google Earth Engine Scripts

- Memory management: Batch processing with `.limit()` and `.aside()`
- Export configuration: Drive export with proper pyrampling and scale
- Error handling: Try-catch blocks for failed operations
- Documentation: Inline comments explaining each processing step

### 9.2 Python Package (Primary Implementation)

**Required libraries:**
- `earthengine-api` — GEE integration
- `rasterio`, `geopandas`, `pyogrio` — Geospatial I/O
- `numpy`, `pandas`, `scipy` — Numerical computing
- `scikit-learn` — Machine learning (Random Forest, BRT)
- `statsmodels`, `pyGAM` — GAMs, panel models
- `xarray` — Multi-dimensional climate data
- `typer` — CLI framework

**Standard script structure:**
1. Module docstring with purpose
2. Imports and custom functions
3. Data loading with quality checks
4. Processing pipeline with progress logging
5. Validation and statistical testing
6. Visualization with consistent themes
7. Export with proper metadata

### 9.3 Quality Assurance Checklist

- [ ] All projections consistent (WGS84 / UTM Zone 46N)
- [ ] File paths verified and exist
- [ ] Units clearly specified in all outputs
- [ ] Statistical significance testing included
- [ ] Error bars / confidence intervals on all plots
- [ ] Reproducible random seeds for Monte Carlo methods
- [ ] Spatial block CV (not naive random CV)
- [ ] Novel climate zones flagged with MESS

---

## 10. Current Processing Status & Gap Analysis

### 10.1 Implemented Stages (Current Codebase)

| Stage | File | Status |
|---|---|---|
| AGB Projection (2024) | `pipelines/agb_projection.py` | ✅ Complete |
| BGB Estimation | `pipelines/bgb_estimation.py` | ✅ Complete |
| Ensemble AGB (100m) | `pipelines/ensemble_agb.py` | ✅ Complete (uses GEDI) |
| Carbon & CO₂ Estimation | `pipelines/carbon_stock.py` | ✅ Complete |
| NPP Trend Analysis | `pipelines/npp_trends.py` | ✅ Complete (Mann-Kendall + Theil-Sen) |
| Validation | `pipelines/validation.py` | ✅ Complete (k-fold CV) |

### 10.2 Planned / Missing Stages

| Stage | File | Status | Notes |
|---|---|---|---|
| SOC Modeling | `pipelines/soc_modeling.py` | ❌ Not started | SoilGrids + RothC |
| Climate Projections | `pipelines/climate_projection.py` | ❌ Not started | CMIP6 SSPs, GAM/BRT |
| Uncertainty Quantification | `pipelines/uncertainty.py` | ❌ Not started | Monte Carlo + Sobol |
| Disturbance Modeling | (TBD) | ❌ Not started | Fire + forest loss |
| Dead Wood & Litter | (TBD) | ❌ Not started | Tier 1 IPCC |

### 10.3 Methodology Gaps

| Concept Feature | Gap Description |
|---|---|
| SoilGrids / SOC | No soil data integration at all |
| RothC | No SOC process model |
| CMIP6 / SSPs | Only historical 2014–2024; no future projections |
| INLA-SPDE + RF hybrid | Uses plain RF; no spatial Bayesian model |
| Monte Carlo uncertainty | No uncertainty propagation |
| VPD / PET / water balance | Only temperature/precipitation (if any) |
| Disturbance / fire | No fire or forest loss modeling |
| Dead wood & litter pools | Not included |
| Spatial block CV | Uses standard k-fold, not blocked |
| Novel climate detection | No MESS or extrapolation diagnostics |
| Sobol variance decomposition | No uncertainty attribution |

---

## 11. Policy & Carbon Market Strategy

### 11.1 Article 6 Readiness

Bhutan is establishing a **National Carbon Registry** and Carbon Markets Policy. Scientific rigor in carbon accounting is prerequisite for ensuring "additionality" and "permanence" in international carbon finance. This research provides:
- High-resolution, spatially explicit projections for district-level carbon auditing
- Robust crediting baselines under multiple SSP scenarios
- Uncertainty-quantified estimates suitable for technical assessment under UNFCCC

### 11.2 Community Forestry

Only 4% of forests are under community management, but community forests have potential to **double their carbon stocks** through improved management by Community Forest Management Groups (CFMGs). This research analyzes community forest carbon sequestration as a Nature-based Solution (NbS) balancing conservation with livelihood goals.

### 11.3 Data Sovereignty

NFI plot data will be handled under data-sharing agreements, with only aggregated or anonymized outputs released, consistent with national ownership of forest inventory data.

---

## 12. Computational Considerations

- **Environment:** Specify computing environment (HPC cluster or cloud compute)
- **Parallelization:** Tile-based processing; joblib/multiprocessing for Monte Carlo
- **GCM subsetting:** Use representative subset of GCMs preserving ensemble spread (not all ~50+ models)
- **Memory management:** Chunked raster processing for national-scale 500m/250m grids

---

## 13. Usage Instructions

### 13.1 CLI Commands (Current)

```powershell
forest-carbon preflight --config config/scenarios.yaml
forest-carbon smoke --config config/scenarios.yaml
forest-carbon run --config config/scenarios.yaml
forest-carbon sanity --config config/scenarios.yaml
forest-carbon run --config config/scenarios.yaml --stage agb_projection --stage bgb_estimation
forest-carbon gee export-agb-evi --config config/scenarios.yaml
forest-carbon gee export-npp --config config/scenarios.yaml
forest-carbon download-worldcover --config config/scenarios.yaml
```

### 13.2 Planned CLI Commands (Future)

```powershell
forest-carbon run --config config/scenarios.yaml --stage soc_modeling
forest-carbon run --config config/scenarios.yaml --stage climate_projection
forest-carbon run --config config/scenarios.yaml --stage uncertainty
forest-carbon project --config config/scenarios.yaml --ssp ssp126 --year 2050
```

---

## 14. References & Works Cited

1. Kingdom of Bhutan Third Nationally Determined Contribution (Provisional) — UNFCCC
2. National REDD+ Strategy & Action Plan — DoFPS, Bhutan
3. Bhutan Reaffirms Carbon Neutral Commitment in Third NDC — MoENR
4. Annual Report on Bhutan's Smooth Transition Strategy (13th FYP) — UN DESA
5. Thirteenth Five Year Plan — Trashiyangtse Dzongkhag
6. Carbon sequestration potential of community forests in Bhutan — PMC
7. National Forest Inventory Report Launch — Bhutan for Life
8. National Forest Inventory Volume I & II — Bhutan for Life
9. Forest Types of Bhutan — ResearchGate
10. Projecting future ACSR of alpine forest — PMC (Tibetan Plateau climate sensitivity)
11. ESA CCI Biomass Algorithm Theoretical Basis Document
12. SoilGrids 2.0: 250m global soil property maps
13. RothC model documentation — Rothamsted Research
14. Space-for-time substitution in ecology — methodological guidance
15. Nonstationarity in ecological relationships — review
16. Vapor Pressure Deficit and vegetation growth — global synthesis
17. Hargreaves–Samani PET method — temperature-based evapotranspiration
18. Climatic Water Deficit — biologically relevant water-stress indicator
19. MESS — Multivariate Environmental Similarity Surface for extrapolation detection
20. Sobol sensitivity analysis — variance-based global sensitivity
21. blockCV — spatially blocked cross-validation for ecological data
22. Hansen Global Forest Change — 30m annual forest loss/loss-year
23. MODIS MCD64A1 — monthly global burned area product
24. Copernicus Fire Weather Index — meteorological fire danger indicator
25. GEDI L4A v2 — biomass density predictions from RH metrics
26. IPCC 2006 Guidelines — carbon fraction and root:shoot defaults
27. WorldClim CMIP6 — downscaled climate projections
28. CHELSA — high-resolution climatologies with orographic correction
29. BhutanBioClims — 250m national downscaled bioclimatic variables
30. ERA5 — ECMWF global reanalysis

---

*This document integrates the Master Prompt, Research Proposal, Deep Research Report, and Code Base context into a single authoritative reference for the Forest Carbon Modeling project for Bhutan. It serves as the canonical source for methodology, data sources, output specifications, and planned future development.*
