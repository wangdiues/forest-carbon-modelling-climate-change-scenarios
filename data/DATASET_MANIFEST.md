# DATASET REQUIREMENTS & DOWNLOAD MANIFEST

**Last updated:** 2026-04-08
**Legend:** ✅ Present | ❌ Missing | ⚠ Partial/Manual needed

### 1. Remote Sensing (Sentinel-2)
- [ ] ❌ Sentinel-2 NDVI (30m) → data/rasters/Sentinel-2/NDVI/
  - Source: Copernicus Data Space or compute via GEE
- [ ] ❌ Sentinel-2 RedEdge (30m) → data/rasters/Sentinel-2/RedEdge/
  - Source: Copernicus Data Space or compute via GEE

### 2. GEDI LiDAR
- [ ] ❌ GEDI L2B/L4A Biomass (CSV/H5) → data/tables/GEDI_L2B/gedi_l2b_bhutan.csv
  - Source: NASA Earthdata Search → search "GEDI_L4A" → bbox over Bhutan
  - Required columns: `lon`, `lat`, `agb_gedi`

### 3. Topography (SRTM)
- [x] ✅ SRTM DEM (12.5m) → data/rasters/Topography/SRTM_DEM/DEM_Bhutan_12.5NG.tif
- [x] ✅ SRTM Slope (30m) → data/rasters/Topography/Slope/srtm_slope_30m.tif
- [x] ✅ SRTM Aspect (30m) → data/rasters/Topography/Aspect/srtm_aspect_30m.tif

### 4. Soil (SoilGrids 2.0)
- [ ] ❌ Soil Organic Carbon (0-30cm) → data/rasters/Soil/SoilGrids_SOC/
  - Source: https://files.isric.org/soilgrids/latest/data/soc/
  - Layers: soc_0-5cm_mean, soc_5-15cm_mean, soc_15-30cm_mean
- [ ] ❌ Bulk Density → data/rasters/Soil/BulkDensity/
  - Source: https://files.isric.org/soilgrids/latest/data/bdod/
- [ ] ❌ Soil pH → data/rasters/Soil/pH/
  - Source: https://files.isric.org/soilgrids/latest/data/phh2o/
- [ ] ❌ CEC → data/rasters/Soil/CEC/
  - Source: https://files.isric.org/soilgrids/latest/data/cec/
- [ ] ❌ Soil Texture (Clay) → data/rasters/Soil/Texture/
  - Source: https://files.isric.org/soilgrids/latest/data/clay/
- [ ] ❌ SOC Depth Layers (0-5, 5-15, 15-30, 30-60, 60-100 cm) → data/rasters/Soil/SoilGrids_Depths/
  - Source: https://files.isric.org/soilgrids/latest/data/ocs/

### 5. Ground Inventory (NFI)
- [ ] ❌ NFI Plot Data (full CSV) → data/tables/NFI_Field_Data/NFI_plots.csv
  - ⚠ Sample exists: NFI_plots_sample.csv
  - Source: Bhutan Department of Forest and Park Services (2nd NFI, 2021-2022)
- [x] ✅ NFI Plot Shapefiles → data/shapefiles/Forest_Inventory/NFI_Plots/All_plots.shp

### 6. Administrative & Land Cover
- [x] ✅ Dzongkhag Boundaries → data/shapefiles/Administrative/Dzongkhags/Dzongkhag Boundary.shp
- [x] ✅ Protected Areas → data/shapefiles/Administrative/Protected_Areas/Protected_Areas.shp
- [x] ✅ Biological Corridors → data/shapefiles/Administrative/Protected_Areas/Biological_Corridors.shp
- [x] ✅ LULC 2020 → data/shapefiles/LandCover/LULC_2020/Land Use Land Cover 2020.shp
- [x] ✅ LCMP 2016 → data/shapefiles/LandCover/LCMP_2016/LULC2016.shp
- [x] ✅ Forest Types → data/shapefiles/LandCover/Forest_types/ForestTypeMap.shp

### 7. ESA WorldCover (10m)
- [x] ✅ ESA WorldCover 2021 (10m) → data/rasters/LandCover/ESA_WorldCover_2021/
  - Tiles present: N24E087, N24E090, N27E087, N27E090 (~117-98 MB each)
  - Mosaic: ESA_WorldCover_2021_Bhutan_mosaic.tif (285.9 MB)

### 8. Productivity Time-Series (MODIS)
- [ ] ❌ MODIS NPP (2014-2024) → data/rasters/NPP_2014-2024/
  - Source: NASA LP DAAC (MCD17A3HGF) or GEE export
  - Run GEE: scripts/GEE_02_NPP_Export.js
  - Or: `python scripts/download_all_data.py --modis-npp`

### 9. ESA CCI Biomass & EVI
- [ ] ❌ AGB 2014 (500m) → data/rasters/AGB_2014_500m.tif
  - Note: ESA CCI has no 2014 file; reconstruct via GEE gee_upload_script.js
- [x] ✅ AGB 2020 (100m) → data/rasters/AGB_2020_100m.tif
  - Downloaded via THREDDS (ESA CCI v4.0, 2020); 3769x1800px, 0-367 Mg/ha
- [ ] ❌ AGB 2020 (500m resampled) → data/rasters/AGB_2020_500m.tif
  - Resample AGB_2020_100m.tif via GEE or gdal (needed for pipeline)
- [ ] ❌ EVI mean 2014 (500m) → data/rasters/EVI_mean_2014_500m.tif
- [ ] ❌ EVI mean 2020 (500m) → data/rasters/EVI_mean_2020_500m.tif
- [ ] ❌ EVI slope 2014-2020 → data/rasters/EVI_slope_2014_2020_500m.tif
  - Source: GEE script GEE_01_AGB_EVI_Prep.js (EVI section only)

### 10. Climate Projections (CMIP6 Bioclims)
- [x] ✅ Bio1-Bio19 for 10 GCMs → data/rasters/CMIP6_Bioclims/
  - Models: ACCESS-CM2, CNRM-CM6-1, CNRM-ESM2-1, INM-CM4-8, INM-CM5-0,
            MIROC-ES2L, MIROC6, MPI-ESM1-2-LR, MRI-ESM2-0, NorESM2-MM
  - Periods: historical (1986-2015), 2021-2050 (SSP126/245/370/585), 2051-2080
  - ~2,500+ files present

### 11. Forest Disturbances
- [ ] ❌ Hansen Global Forest Change (Loss/Gain 2001-2023) → data/rasters/Disturbances/Forest_Loss/
  - Source: https://glad.earthdata.nasa.gov/
- [ ] ❌ MODIS/VIIRS Burned Area (MCD64A1) → data/rasters/Disturbances/Fire/
  - Source: https://ladsweb.modaps.eosdis.nasa.gov/

### 12. Allometric Metadata
- [ ] ❌ Species-Specific Allometric Coefficients (CSV) → data/tables/Metadata/Allometric_Coefficients.csv
  - Required for NFI plot biomass recalibration

---

## Quick Download Commands

```bash
# Derive slope & aspect from existing DEM
python scripts/download_all_data.py --slope-aspect

# Download SoilGrids (no auth needed)
python scripts/download_all_data.py --soilgrids

# Download ESA WorldCover
python scripts/download_all_data.py --esa-worldcover

# All automated downloads (manual steps will still be needed for some)
python scripts/download_all_data.py --all
```

## Manual Downloads Required
| Dataset | Auth | Portal |
|---|---|---|
| GEDI L4A/L4B | NASA Earthdata | https://search.earthdata.nasa.gov |
| ESA CCI AGB/EVI | Free | https://climate.esa.int/en/odp/#/dashboard/biomass |
| MODIS NPP | NASA Earthdata | https://ladsweb.modaps.eosdis.nasa.gov |
| Sentinel-2 | Copernicus | https://dataspace.copernicus.eu |
| NFI Full CSV | Institutional | Contact DoFPS, Bhutan |
| Hansen GFC | NASA Earthdata | https://glad.earthdata.nasa.gov |
| MODIS Burned Area | NASA Earthdata | https://ladsweb.modaps.eosdis.nasa.gov |
