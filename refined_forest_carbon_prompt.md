# MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)

Use this comprehensive prompt in any LLM (ChatGPT CLI, Claude, Gemini) to generate publication-ready code for each method. Each generated script will include data validation, error handling, and export functionality.

## 🎯 Project Overview
**Title:** National-Scale Forest Carbon Sequestration and Trend Analysis in Bhutan using Remote Sensing and Biomass Modeling (2014–2024)

**Objective:** Develop a complete workflow for estimating forest carbon stocks, sequestration rates, and productivity trends across Bhutan using multi-temporal remote sensing data and field validation.

## 📁 Directory Structure
```
F:/Forest_Carbon_Sequestration/
├── data/
│   ├── shapefiles/         # Bhutan boundary, LCMP 2016, Protected Areas, Dzongkhag boundaries
│   ├── rasters/            # All exported GeoTIFFs from GEE (AGB, EVI, NPP, DEM, etc.)
│   ├── field_data/         # NFI plots, validation datasets
│   │   └── NFI_plots.csv   # National Forest Inventory: lat/lon, AGB_observed, BGB_observed, forest_type
│   └── intermediate/       # Temporary processing files
├── scripts/
│   ├── gee/               # Google Earth Engine JavaScript files
│   ├── r/                 # R analysis and visualization scripts
│   └── validation/        # Cross-validation and accuracy assessment
├── outputs/
│   ├── maps/              # Publication-ready maps (PNG, 500 dpi)
│   ├── figures/           # Statistical plots and validation graphics
│   ├── tables/            # CSV results, summary statistics, validation metrics
│   ├── rasters/           # Final GeoTIFF outputs
│   └── reports/           # Summary reports and metadata
```

## 🛰️ Data Sources & Specifications

### Remote Sensing Data
| Dataset | Resolution | Temporal Coverage | Purpose |
|---------|------------|-------------------|---------|
| ESA CCI Biomass | 100m → 500m | 2014, 2020 | AGB baseline and change |
| GEDI L2B | Point data | 2019-2023 | Biomass validation |
| Sentinel-2 (B4,B5,B6,B7,B8) | 10m → 500m | 2014-2024 | Spectral indices |
| MODIS EVI (MOD13Q1) | 250m → 500m | 2014-2024 | Productivity trends |
| MODIS NPP (MOD17A3HGF) | 500m | 2014-2024 | Net Primary Productivity |
| SRTM DEM | 30m → 500m | Static | Topographic variables |

### Ancillary Data
- **LCMP 2016:** Land cover classification (forest types, non-forest)
- **Protected Areas:** Spatial boundaries for conservation analysis
- **Dzongkhag Boundaries:** Administrative units for reporting
- **NFI Plot Data:** Ground truth measurements with forest type stratification

## 🔬 Methodology Workflow

### Phase 1: Data Preprocessing & Quality Control
1. **Spatial Harmonization:** Resample all datasets to 500m resolution, WGS84 projection
2. **Cloud Masking:** Apply QA bands for Sentinel-2 and MODIS data
3. **Outlier Detection:** Statistical filtering for extreme values (>3σ from mean)
4. **Gap Filling:** Temporal interpolation for missing data points

### Phase 2: Biomass Estimation & Projection
1. **AGB Estimation (2014, 2020):** Direct from ESA CCI Biomass with local calibration
2. **AGB Projection (2024):** Time-series forecasting using EVI trends
   ```
   AGB₂₀₂₄ = AGB₂₀₂₀ + (ΔEVI₂₀₂₀₋₂₀₂₄ × α)
   where α = regression coefficient from AGB~EVI relationship
   ```
3. **BGB Estimation:** IPCC Tier 1 root-to-shoot ratios by forest type
4. **Uncertainty Propagation:** Monte Carlo simulation for error estimation

### Phase 3: Carbon Accounting
1. **Carbon Stock Calculation:**
   ```
   C_total (tC/ha) = 0.47 × (AGB + BGB)
   CO₂_equivalent (tCO₂/ha) = C_total × 3.67
   ```
2. **Sequestration Rate:** Annual carbon accumulation (tC/ha/year)
3. **Carbon Density Mapping:** Spatial distribution by forest type and elevation

### Phase 4: Productivity Analysis
1. **NPP Trend Analysis:** Mann-Kendall test + Theil-Sen slope estimator
2. **Phenology Metrics:** EVI-based growing season parameters
3. **Climate-Productivity Relationships:** Correlation with temperature/precipitation

### Phase 5: Validation & Accuracy Assessment
1. **Stratified Validation:** By forest type, elevation zone, and management status
2. **Statistical Metrics:** RMSE, MAE, R², MBE, bias correction
3. **Spatial Autocorrelation:** Moran's I for residual analysis
4. **Cross-Validation:** k-fold spatial blocking to avoid overfitting

## 📊 Output Specifications

### Maps (PNG, 500 dpi, A4 landscape)
- **Required Elements:** North arrow, scale bar, legend, coordinate grid, title, data source
- **Color Schemes:** Viridis/plasma for continuous data, ColorBrewer for categorical
- **Layout:** ggplot2 + tmap with consistent styling across all maps

### Statistical Outputs
- **Tables:** CSV format with metadata headers
- **Figures:** PNG format, publication-ready with proper axis labels and units
- **Validation Plots:** Observed vs. Predicted with 1:1 line, confidence intervals

### Raster Outputs (GeoTIFF)
- **Compression:** LZW compression for file size optimization
- **Metadata:** Complete spatial reference, data source, processing date
- **Naming Convention:** YYYY_VariableName_Resolution_ProcessingLevel.tif

## 💻 Script Generation Requirements

### Google Earth Engine Scripts
- **Memory Management:** Batch processing with .limit() and .aside() functions
- **Export Configuration:** Drive export with proper pyramiding and scale
- **Error Handling:** Try-catch blocks for failed operations
- **Documentation:** Inline comments explaining each processing step

### R Scripts
**Required Libraries:**
```r
library(terra)      # Raster processing
library(sf)         # Vector operations  
library(ggplot2)    # Publication plots
library(tmap)       # Cartographic mapping
library(dplyr)      # Data manipulation
library(readr)      # File I/O
library(Metrics)    # Validation statistics
library(trend)      # Time series analysis
library(corrplot)   # Correlation matrices
```

**Standard Script Structure:**
1. Header with purpose, author, date
2. Library loading and custom functions
3. Data import with quality checks
4. Processing pipeline with progress indicators
5. Validation and statistical testing
6. Visualization with consistent themes
7. Export with proper metadata

### Quality Assurance Checklist
- [ ] All projections consistent (WGS84/UTM Zone 46N)
- [ ] File paths use forward slashes and exist
- [ ] Units clearly specified in all outputs
- [ ] Statistical significance testing included
- [ ] Error bars/confidence intervals on plots
- [ ] Reproducible random seeds for Monte Carlo methods

## 🎨 Visualization Standards

### Map Design Principles
- **Typography:** Readable fonts (Arial/Helvetica, min 8pt)
- **Color Accessibility:** Colorblind-friendly palettes with sufficient contrast
- **Scale Appropriateness:** Level of detail matches map scale
- **Coordinate Systems:** UTM Zone 46N for detailed analysis, WGS84 for overview maps

### Statistical Plots
- **Error Representation:** Standard deviation bands, confidence intervals
- **Trend Lines:** Robust regression with uncertainty quantification
- **Axis Formatting:** Scientific notation for large numbers, proper units

## 🔄 Usage Instructions

1. **Method Selection:** Choose specific methodology section (e.g., "AGB Estimation")
2. **Prompt Format:** 
   ```
   "Generate GEE + R scripts for [Section X.X: Method Name] following the master prompt specifications. Include data validation, statistical testing, visualization, and export functionality."
   ```
3. **Code Review:** Verify spatial consistency, file paths, and error handling
4. **Testing:** Run on subset data before full national-scale processing

## 📋 Current Processing Status
**Next Step:** User will specify which methodology section to implement. Each generated script will be complete, documented, and ready for execution with proper error handling and validation procedures.

---
*This prompt generates production-ready code for peer-reviewed forest carbon research with full traceability and reproducibility.*