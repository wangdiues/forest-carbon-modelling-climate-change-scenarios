// =============================================================================
// GEE Script 05 — Hansen Forest Loss & MODIS Burned Area Export
// Project  : Bhutan Forest Carbon Modelling
// Author   : Forest Carbon Team
// Updated  : 2026-04-11
// =============================================================================
//
// PURPOSE:
//   Export two forest disturbance datasets used to account for carbon loss
//   and forest degradation in the modelling pipeline:
//     1. Hansen GFC — annual forest loss year (2001–2023, 30m)
//     2. Hansen GFC — tree cover in 2000 (baseline canopy cover, 30m)
//     3. MODIS MCD64A1 — burned area composite (2014–2024, 500m)
//
// INPUTS:
//   - AOI      : projects/concise-orb-492302-p8/assets/bhutan
//   - Hansen   : UMD/hansen/global_forest_change_2023_v1_11
//   - MODIS    : MODIS/061/MCD64A1 (monthly burned area, 500m)
//
// OUTPUTS (saved to Google Drive → Forest_Carbon_Bhutan/):
//   - Hansen_lossyear.tif       → data/rasters/Disturbances/Forest_Loss/
//   - Hansen_treecover2000.tif  → data/rasters/Disturbances/Forest_Loss/
//   - MODIS_BurnedArea_2014_2024.tif → data/rasters/Disturbances/Fire/
//
// BAND MEANINGS:
//   lossyear      : Year of gross forest cover loss (1=2001 … 23=2023); 0=no loss
//   treecover2000 : % tree canopy cover in year 2000 (0–100)
//   BurnDate      : Julian day of burning (1–366); maximum across 2014-2024
//
// NOTES:
//   - Hansen v1.11 covers 2001–2023 at 30m Landsat resolution
//   - MODIS burned area uses the max BurnDate across all months 2014-2024
//     → represents the most recent or most severe burn per pixel
//   - For yearly fire frequency analysis, export per-year composites instead
// =============================================================================

// -----------------------------------------------------------------------------
// 1. CONFIGURATION
// -----------------------------------------------------------------------------

var AOI           = ee.FeatureCollection('projects/concise-orb-492302-p8/assets/bhutan');
var EXPORT_FOLDER = 'Forest_Carbon_Bhutan';
var FIRE_START    = '2014-01-01';
var FIRE_END      = '2024-12-31';

Map.centerObject(AOI, 7);

// -----------------------------------------------------------------------------
// 2. HANSEN GLOBAL FOREST CHANGE
// -----------------------------------------------------------------------------

var hansen = ee.Image('UMD/hansen/global_forest_change_2023_v1_11').clip(AOI);

var lossYear     = hansen.select('lossyear');
var treecover2000 = hansen.select('treecover2000');

// Visualise
Map.addLayer(treecover2000, {min: 0, max: 100, palette: ['white','#78c679','#005a32']},
  'Tree Cover 2000 (%)', false);
Map.addLayer(lossYear.selfMask(), {min: 1, max: 23, palette: ['#fee5d9','#a50f15']},
  'Forest Loss Year (2001-2023)', false);

print('Hansen GFC bands:', hansen.bandNames());
print('Loss year range (0=no loss, 1=2001 … 23=2023):',
  lossYear.reduceRegion({reducer: ee.Reducer.minMax(), geometry: AOI.geometry(),
    scale: 500, maxPixels: 1e8}));

// -----------------------------------------------------------------------------
// 3. MODIS BURNED AREA (MCD64A1)
// -----------------------------------------------------------------------------

var burnedArea = ee.ImageCollection('MODIS/061/MCD64A1')
  .filterDate(FIRE_START, FIRE_END)
  .filterBounds(AOI)
  .select('BurnDate')
  .max()  // maximum Julian burn date across all months — proxy for most recent burn
  .clip(AOI);

Map.addLayer(burnedArea.selfMask(),
  {min: 1, max: 366, palette: ['yellow','orange','red']},
  'Burned Area (max BurnDate 2014-2024)', false);

print('Burned area (BurnDate max):', burnedArea.reduceRegion({
  reducer: ee.Reducer.minMax(), geometry: AOI.geometry(),
  scale: 500, maxPixels: 1e8
}));

// -----------------------------------------------------------------------------
// 4. EXPORT TO GOOGLE DRIVE
// -----------------------------------------------------------------------------

// Hansen — forest loss year
Export.image.toDrive({
  image          : lossYear,
  description    : 'Hansen_lossyear',
  folder         : EXPORT_FOLDER,
  fileNamePrefix : 'Hansen_lossyear',
  region         : AOI.geometry().bounds(),
  scale          : 30,
  crs            : 'EPSG:4326',
  maxPixels      : 1e10
});

// Hansen — tree cover 2000 baseline
Export.image.toDrive({
  image          : treecover2000,
  description    : 'Hansen_treecover2000',
  folder         : EXPORT_FOLDER,
  fileNamePrefix : 'Hansen_treecover2000',
  region         : AOI.geometry().bounds(),
  scale          : 30,
  crs            : 'EPSG:4326',
  maxPixels      : 1e10
});

// MODIS burned area composite
Export.image.toDrive({
  image          : burnedArea,
  description    : 'MODIS_BurnedArea_2014_2024',
  folder         : EXPORT_FOLDER,
  fileNamePrefix : 'MODIS_BurnedArea_2014_2024',
  region         : AOI.geometry().bounds(),
  scale          : 500,
  crs            : 'EPSG:4326',
  maxPixels      : 1e10
});

print('3 disturbance export tasks created. Go to Tasks tab and click Run on each.');
