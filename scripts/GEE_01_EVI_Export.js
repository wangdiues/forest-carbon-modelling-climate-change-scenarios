// =============================================================================
// GEE Script 01 — MODIS EVI Export (2014, 2020, Slope)
// Project  : Bhutan Forest Carbon Modelling
// Author   : Forest Carbon Team
// Updated  : 2026-04-11
// =============================================================================
//
// PURPOSE:
//   Compute and export three EVI-derived rasters used as predictors in the
//   ensemble AGB model:
//     1. Mean EVI 2014  (annual composite, MODIS MOD13Q1)
//     2. Mean EVI 2020  (annual composite, MODIS MOD13Q1)
//     3. EVI Slope      (linear trend slope 2014–2020, delta EVI per year)
//
// INPUTS:
//   - AOI : projects/concise-orb-492302-p8/assets/bhutan
//   - Collection : MODIS/061/MOD13Q1 (16-day, 250m, EVI band)
//
// OUTPUTS (saved to Google Drive → Forest_Carbon_Bhutan/):
//   - EVI_mean_2014_500m.tif      → data/rasters/EVI_mean_2014_500m.tif
//   - EVI_mean_2020_500m.tif      → data/rasters/EVI_mean_2020_500m.tif
//   - EVI_slope_2014_2020_500m.tif → data/rasters/EVI_slope_2014_2020_500m.tif
//
// UNITS:
//   - Raw EVI is scaled by 0.0001 in MODIS → output range ~0.0 to 1.0
//   - Slope unit: delta EVI per year
//
// RESOLUTION: 500m (resampled to MODIS MOD17 grid for alignment with NPP)
//
// NOTES:
//   - EVI = 2.5 * (NIR - Red) / (NIR + 6*Red - 7.5*Blue + 1)
//   - Slope computed via linear regression (time band = year - 2014)
//   - Positive slope = greening trend; negative = browning
// =============================================================================

// -----------------------------------------------------------------------------
// 1. CONFIGURATION
// -----------------------------------------------------------------------------

var AOI = ee.FeatureCollection('projects/concise-orb-492302-p8/assets/bhutan');
var EXPORT_FOLDER = 'Forest_Carbon_Bhutan';
var SCALE_FACTOR  = 0.0001;  // MODIS EVI raw → dimensionless

// Export at 500m in WGS84 — avoids MODIS sinusoidal CRS parsing errors
var MODIS_SCALE = 500;

Map.centerObject(AOI, 7);
Map.addLayer(AOI, {color: 'gray'}, 'Bhutan Boundary');

// -----------------------------------------------------------------------------
// 2. LOAD MODIS EVI COLLECTION (2014–2020)
// -----------------------------------------------------------------------------

var eviCol = ee.ImageCollection('MODIS/061/MOD13Q1')
  .filterDate('2014-01-01', '2020-12-31')
  .filterBounds(AOI)
  .select('EVI');

// -----------------------------------------------------------------------------
// 3. ANNUAL MEAN EVI — 2014 AND 2020
// -----------------------------------------------------------------------------

var evi2014 = eviCol
  .filterDate('2014-01-01', '2014-12-31')
  .mean()
  .multiply(SCALE_FACTOR)
  .clip(AOI)
  .rename('EVI_2014');

var evi2020 = eviCol
  .filterDate('2020-01-01', '2020-12-31')
  .mean()
  .multiply(SCALE_FACTOR)
  .clip(AOI)
  .rename('EVI_2020');

// Visualise
var eviVis = {min: 0, max: 0.8, palette: ['#FEF9E7','#F7DC6F','#82E0AA','#2ECC71','#1D8348']};
Map.addLayer(evi2014, eviVis, 'Mean EVI 2014', false);
Map.addLayer(evi2020, eviVis, 'Mean EVI 2020', false);

// -----------------------------------------------------------------------------
// 4. EVI LINEAR TREND SLOPE (2014–2020)
// -----------------------------------------------------------------------------
// Adds a 'time' band = (year - 2014), then fits linear regression per pixel.
// The 'scale' band of the result = slope (delta EVI / year).

var eviWithTime = eviCol.map(function(img) {
  var yr = ee.Image.constant(img.date().get('year')).toFloat().subtract(2014);
  return img.addBands(yr.rename('time').float());
});

var eviSlope = eviWithTime
  .select(['time', 'EVI'])
  .reduce(ee.Reducer.linearFit())  // output bands: 'scale' (slope), 'offset'
  .select('scale')
  .multiply(SCALE_FACTOR)
  .clip(AOI)
  .rename('EVI_slope');

Map.addLayer(eviSlope, {min: -0.01, max: 0.01, palette: ['red','white','green']},
  'EVI Slope 2014-2020', false);

// -----------------------------------------------------------------------------
// 5. EXPORT TO GOOGLE DRIVE
// -----------------------------------------------------------------------------

Export.image.toDrive({
  image          : evi2014,
  description    : 'EVI_mean_2014_500m',
  fileNamePrefix : 'EVI_mean_2014_500m',
  folder         : EXPORT_FOLDER,
  region         : AOI.geometry().bounds(),
  scale          : MODIS_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e10
});

Export.image.toDrive({
  image          : evi2020,
  description    : 'EVI_mean_2020_500m',
  fileNamePrefix : 'EVI_mean_2020_500m',
  folder         : EXPORT_FOLDER,
  region         : AOI.geometry().bounds(),
  scale          : MODIS_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e10
});

Export.image.toDrive({
  image          : eviSlope,
  description    : 'EVI_slope_2014_2020_500m',
  fileNamePrefix : 'EVI_slope_2014_2020_500m',
  folder         : EXPORT_FOLDER,
  region         : AOI.geometry().bounds(),
  scale          : MODIS_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e10
});

print('3 EVI export tasks created. Go to Tasks tab and click Run on each.');
