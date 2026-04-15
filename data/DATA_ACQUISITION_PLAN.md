# Data Acquisition Plan — Bhutan Forest Carbon Modelling
**Ordered: Simplest → Hardest | NFI data excluded (acquired personally)**

---

## PRIORITY GAPS — Download These First
> Everything else in STAGE 1–4 is already present on disk.
> Only these 3 datasets are missing or broken.

---

### GAP 1 — PALSAR-2 Real AGB Mosaic (JAXA AUIG) ⚠ BROKEN FILE
**Status:** `data/rasters/PALSAR_AGB_2015_500m.tif` exists but is **unusable** — every pixel = 600.0 Mg/ha (placeholder).
**Impact:** Without this, the 2014 AGB baseline has no SAR-based cross-check against ESA CCI.

**Download steps:**
1. Register free at **auig2.jaxa.jp** (JAXA Earth Observation Research Center)
2. Go to: Global 25m Resolution PALSAR-2/PALSAR Mosaic → Annual Mosaic
3. Select year **2015** and **2020**, region = Bhutan (approx 88–93°E, 26–29°N)
4. Download tiles in DN (digital number) format — typically 1×1 degree tiles
5. Layers needed per tile: `_sl_HH.tif`, `_sl_HV.tif`, `_linci.tif`, `_mask.tif`

**Conversion from DN to AGB (JAXA formula):**
```python
import numpy as np
# DN to sigma0 (dB)
sigma0_HV = 10 * np.log10(HV_DN.astype(float)**2) - 83.0
# sigma0 to AGB (Saatchi et al. calibration for Asia)
AGB = np.exp(0.77 * sigma0_HV + 5.84)   # approximate; use JAXA's provided lookup
```

**Target paths:**
```
data/rasters/PALSAR_AGB_2015_500m.tif   ← replace broken file
data/rasters/PALSAR_AGB_2020_500m.tif   ← new, for change detection
data/rasters/PALSAR_FNF_2015_500m.tif   ← forest/non-forest mask (bonus)
```

---

### GAP 2 — GEDI L4B Gridded AGB (NASA EarthData)
**Status:** Not present. Current GEDI is only 1,826 sparse shot points.
**Impact:** L4B gives wall-to-wall 1km AGB for all of Bhutan — proper map validation.

**Download steps:**
1. Go to **lpdaac.usgs.gov** → search "GEDI L4B"
2. Dataset: `GEDI Level 4B Gridded Aboveground Biomass Density, Version 2.1`
   - DOI: 10.3334/ORNLDAAC/2299
3. Use **Earthdata Search** (`search.earthdata.nasa.gov`) with bounding box:
   - West: 88.7, East: 92.2, South: 26.7, North: 28.4
4. Download HDF5 tiles covering Bhutan (typically 2–4 tiles)
5. Convert to GeoTIFF using the `h5py` script below:

```python
import h5py, rasterio, numpy as np
from rasterio.transform import from_bounds

def gedi_l4b_to_tif(h5_path, out_path):
    with h5py.File(h5_path, 'r') as f:
        agbd = f['MU/mean_agbd'][:]          # mean AGB Mg/ha
        lat  = f['lat_lowestmode'][:]
        lon  = f['lon_lowestmode'][:]
    # grid at 1km resolution — save as raster
    # (use rasterize or griddata depending on tile structure)
    np.save(out_path.replace('.tif','.npy'), agbd)
    print(f"Saved {agbd.shape} → {out_path}")
```

**Target path:**
```
data/rasters/GEDI_L4B_AGB_1km.tif
```

---

### GAP 3 — ESA CCI Biomass Time Series 2015–2019 (ESA Climate Office)
**Status:** Have 2014 and 2020 only. Missing intermediate years for temporal trend.
**Impact:** 5 time points (2015–2019) instead of 2-point interpolation → proper trend line.

**Download steps:**
1. Go to **climate.esa.int/en/projects/biomass/data/** → "Download Data"
2. Select: Biomass CCI v5.0 → years **2015, 2016, 2017, 2018, 2019**
3. Region clip: Bhutan bounding box (88.7–92.2°E, 26.7–28.4°N)
4. Format: GeoTIFF, 100m resolution

**Or use the existing download script** (update year loop):
```python
# In scripts/esa_biomass_download.py, change:
YEARS = [2015, 2016, 2017, 2018, 2019]   # add these to existing 2020
```

**Target paths:**
```
data/rasters/AGB_2015_100m.tif
data/rasters/AGB_2016_100m.tif
data/rasters/AGB_2017_100m.tif
data/rasters/AGB_2018_100m.tif
data/rasters/AGB_2019_100m.tif
```

---

### Priority Summary

| # | Dataset | Source | Fixes | Est. Size |
|---|---------|--------|-------|-----------|
| 1 | PALSAR-2 AGB 2015 + 2020 | JAXA AUIG (free) | Broken baseline file | ~200 MB |
| 2 | GEDI L4B 1km gridded | NASA EarthData (free) | Sparse GEDI validation | ~50 MB |
| 3 | ESA CCI AGB 2015–2019 | ESA CCI Portal (free) | 2-point temporal gap | ~500 MB |

**All accounts are free. Total download: ~750 MB.**

---

## STAGE 1 — Zero Effort: Derive from Existing Data
**Time: ~10 min | Accounts: none**

```bash
cd E:/forest_carbon_modelling_climate_change_scenarios
python scripts/download_all_data.py --slope-aspect
```

Produces:
- `data/rasters/Topography/Slope/srtm_slope_30m.tif`
- `data/rasters/Topography/Aspect/srtm_aspect_30m.tif`

---

## STAGE 2 — Fully Automated Scripts, No Accounts
**Time: ~1-2 hrs download | Accounts: none**

### 2a. ESA WorldCover 2021 (10m)
```bash
python scripts/download_all_data.py --esa-worldcover
```
Downloads 4 tiles from AWS S3, no auth. Fast.

Output: `data/rasters/LandCover/ESA_WorldCover_2021/`

### 2b. ESA CCI Biomass 2020 (direct THREDDS, no account)
```bash
pip install xarray rioxarray
python scripts/esa_biomass_download.py
```
> ⚠ **Important:** The THREDDS server only has years 2010, 2017–2020 — **2014 is not available**.
> Download 2020 now. For 2014, use GEE (Stage 3) with `gee_upload_script.js` which reconstructs
> it from 2020 + Hansen loss data.

Output: `bhutan_biomass_2020.nc` (move to `data/rasters/AGB_2020_100m.tif` after conversion)

### 2c. SoilGrids (SOC, BulkDensity, pH, CEC, Clay — 6 variables × 6 depth layers)
```bash
python scripts/download_all_data.py --soilgrids
```
> ⚠ These are **global GeoTIFFs (~1-2 GB each)**. 36 files total. Start and leave overnight.
> No account needed.

Output: `data/rasters/Soil/SoilGrids_SOC/`, `BulkDensity/`, `pH/`, `CEC/`, `Texture/`, `SoilGrids_Depths/`

---

## STAGE 3 — Google Earth Engine (Free Account, Browser-Based)
**Time: ~2 hrs setup + export queue | Accounts: free GEE account**

Register free at: https://code.earthengine.google.com

Run these scripts **in order** in the GEE Code Editor. All exports go to your Google Drive,
then move them to the correct local paths afterward.

---

### 3a. EVI 2014, EVI 2020, EVI Slope
Open `scripts/GEE_01_AGB_EVI_Prep.js` in GEE Code Editor.

> ⚠ **Skip the AGB section** (lines 33–46 — uses a private asset that won't work).
> Run only the EVI section (Section 3 onward).

Exports to Drive → `Forest_Carbon_Bhutan/`:
- `EVI_mean_2014_500m.tif` → `data/rasters/EVI_mean_2014_500m.tif`
- `EVI_mean_2020_500m.tif` → `data/rasters/EVI_mean_2020_500m.tif`
- `EVI_slope_2014_2020_500m.tif` → `data/rasters/EVI_slope_2014_2020_500m.tif`

---

### 3b. AGB 2014 & AGB 2020
**Prerequisite:** Complete Stage 2b first, then upload the NetCDF to GEE Assets.

Open `scripts/gee_upload_script.js` in GEE Code Editor:
- Replace `users/YOUR_USERNAME/bhutan_biomass_2020` with your GEE asset path
- Run — reconstructs AGB 2014 from 2020 + Hansen forest loss

Exports to Drive → `Forest_Carbon_Bhutan/`:
- `AGB_2014_500m.tif` → `data/rasters/AGB_2014_500m.tif`
- `AGB_2020_500m.tif` → `data/rasters/AGB_2020_500m.tif`

---

### 3c. MODIS NPP 2014–2024
**Prerequisite:** Upload `data/shapefiles/LandCover/LCMP_2016/LULC2016.shp` to GEE Assets first.

Open `scripts/GEE_02_NPP_Export.js` in GEE Code Editor:
- Line 21: replace `users/your_user/lcmp_bhutan_shapefile` with your uploaded asset path
- Run — exports 11 annual files

Exports to Drive → `Forest_Carbon_Bhutan_NPP/`:
- `NPP_Bhutan_2014.tif` through `NPP_Bhutan_2024.tif` → `data/rasters/NPP_2014-2024/`

---

### 3d. GEDI L4A Biomass
Paste the following into a **new GEE script**:

```javascript
var aoi = ee.FeatureCollection("USDOS/LSIB_SIMPLE/2017")
  .filter(ee.Filter.eq('country_na', 'Bhutan'));

var gedi = ee.ImageCollection('LARSE/GEDI/GEDI04_A_002_MONTHLY')
  .filterDate('2019-04-01', '2023-03-31')
  .filterBounds(aoi)
  .select(['agbd', 'l4_quality_flag'])
  .map(function(img) {
    return img.updateMask(img.select('l4_quality_flag').eq(1));
  });

var agbd = gedi.select('agbd').mean().clip(aoi);

Export.table.toDrive({
  collection: ee.FeatureCollection(
    agbd.sample({region: aoi, scale: 25, numPixels: 50000, geometries: true})
  ),
  description: 'gedi_l4a_bhutan',
  folder: 'Forest_Carbon_Bhutan',
  fileFormat: 'CSV'
});
```

Output: rename downloaded CSV columns to `lon`, `lat`, `agb_gedi`
→ `data/tables/GEDI_L2B/gedi_l2b_bhutan.csv`

---

### 3e. Hansen Global Forest Change + MODIS Burned Area
Paste the following into a **new GEE script**:

```javascript
var aoi = ee.FeatureCollection("USDOS/LSIB_SIMPLE/2017")
  .filter(ee.Filter.eq('country_na', 'Bhutan'));

// Hansen Global Forest Change — loss year 2001-2023
var hansen = ee.Image('UMD/hansen/global_forest_change_2023_v1_11').clip(aoi);
Export.image.toDrive({
  image: hansen.select('lossyear'),
  description: 'Hansen_lossyear',
  folder: 'Forest_Carbon_Bhutan',
  scale: 30,
  region: aoi.geometry(),
  maxPixels: 1e10
});

// MODIS Burned Area MCD64A1 — annual composite 2014-2024
var fire = ee.ImageCollection('MODIS/061/MCD64A1')
  .filterDate('2014-01-01', '2024-12-31')
  .select('BurnDate')
  .filterBounds(aoi)
  .max()
  .clip(aoi);
Export.image.toDrive({
  image: fire,
  description: 'MODIS_BurnedArea_2014_2024',
  folder: 'Forest_Carbon_Bhutan',
  scale: 500,
  region: aoi.geometry(),
  maxPixels: 1e10
});
```

Outputs:
- `Hansen_lossyear.tif` → `data/rasters/Disturbances/Forest_Loss/`
- `MODIS_BurnedArea_2014_2024.tif` → `data/rasters/Disturbances/Fire/`

---

### 3f. Sentinel-2 NDVI & RedEdge
Paste the following into a **new GEE script**:

```javascript
var aoi = ee.FeatureCollection("USDOS/LSIB_SIMPLE/2017")
  .filter(ee.Filter.eq('country_na', 'Bhutan'));

var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterDate('2020-10-01', '2021-04-30')
  .filterBounds(aoi)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 20))
  .map(function(img) {
    var mask = img.select('SCL').remap([4, 5, 6], [1, 1, 1], 0).selfMask();
    return img.updateMask(mask);
  });

var ndvi = s2.map(function(img) {
  return img.normalizedDifference(['B8', 'B4']).rename('NDVI');
}).median().clip(aoi);

var rededge = s2.select('B5').median().clip(aoi).rename('RedEdge');

Export.image.toDrive({
  image: ndvi,
  description: 'sentinel2_ndvi_30m',
  folder: 'Forest_Carbon_Bhutan',
  scale: 30,
  region: aoi.geometry(),
  maxPixels: 1e13
});

Export.image.toDrive({
  image: rededge,
  description: 'sentinel2_rededge_30m',
  folder: 'Forest_Carbon_Bhutan',
  scale: 30,
  region: aoi.geometry(),
  maxPixels: 1e13
});
```

Outputs:
- `sentinel2_ndvi_30m.tif` → `data/rasters/Sentinel-2/NDVI/`
- `sentinel2_rededge_30m.tif` → `data/rasters/Sentinel-2/RedEdge/`

> After all GEE exports complete, move all files from Google Drive `Forest_Carbon_Bhutan/`
> into the correct local `data/rasters/` paths.

---

## STAGE 4 — Manual: Allometric Coefficients Table
**Time: ~1 hr | Accounts: free registration at GlobAllomeTree**

1. Go to **globallometree.org** → search for species in Bhutan's forests:
   - Fir (*Abies densa*), Blue Pine (*Pinus wallichiana*), Chirpine (*Pinus roxburghii*), broadleaf mixed
2. For tropical/subtropical broadleaf: use **Chave et al. (2014)** — *Global Change Biology*
   - Equation: `AGB = 0.0673 × (ρ × D² × H)^0.976`
3. Build CSV at `data/tables/Metadata/Allometric_Coefficients.csv`:

| Column | Description |
|---|---|
| `Forest_Type` | Matches values in `config/scenarios.yaml` root_shoot_ratios |
| `a`, `b`, `c` | Equation coefficients |
| `equation_form` | e.g. `a * DBH^b` or `a * (rho * D2 * H)^b` |
| `source` | Citation |

---

## Summary Checklist

| # | Dataset | Method | Destination |
|---|---|---|---|
| 1 | Slope + Aspect | `--slope-aspect` script | `data/rasters/Topography/Slope/` & `Aspect/` |
| 2a | ESA WorldCover 2021 | `--esa-worldcover` script | `data/rasters/LandCover/ESA_WorldCover_2021/` |
| 2b | ESA CCI AGB 2020 | `esa_biomass_download.py` | `data/rasters/AGB_2020_100m.tif` |
| 2c | SoilGrids (6 variables) | `--soilgrids` script | `data/rasters/Soil/*/` |
| 3a | EVI 2014 / 2020 / slope | GEE_01 (EVI section only) | `data/rasters/EVI_*.tif` |
| 3b | AGB 2014 & 2020 | `gee_upload_script.js` | `data/rasters/AGB_*.tif` |
| 3c | MODIS NPP 2014–2024 | GEE_02 | `data/rasters/NPP_2014-2024/` |
| 3d | GEDI L4A | GEE snippet (3d above) | `data/tables/GEDI_L2B/gedi_l2b_bhutan.csv` |
| 3e | Hansen GFC + Fire | GEE snippet (3e above) | `data/rasters/Disturbances/*/` |
| 3f | Sentinel-2 NDVI/RedEdge | GEE snippet (3f above) | `data/rasters/Sentinel-2/*/` |
| 4 | Allometric Coefficients | GlobAllomeTree + Chave 2014 | `data/tables/Metadata/Allometric_Coefficients.csv` |
| — | NFI full CSV | DoFPS Bhutan (personal) | `data/tables/NFI_Field_Data/NFI_plots.csv` |

---

## Recommended Order for Today

1. **Now (10 min):** Run Stage 1 — slope & aspect
2. **Now (30 min):** Run Stage 2a and 2b
3. **Tonight (overnight):** Start Stage 2c soilgrids in background
4. **Tomorrow:** Create GEE account, run all Stage 3 exports in one session — they queue in GEE Tasks and export to Drive while you work
5. **Anytime:** Stage 4 allometric coefficients (literature only, no downloads)
