// =============================================================================
// GEE Script 06 — Sentinel-2 NDVI & Red Edge Export
// Project  : Bhutan Forest Carbon Modelling
// Author   : Forest Carbon Team
// Updated  : 2026-04-11
// =============================================================================
//
// PURPOSE:
//   Compute and export two Sentinel-2 spectral predictors used in the ensemble
//   AGB model:
//     1. NDVI  — Normalised Difference Vegetation Index (B8-NIR / B4-Red)
//     2. RedEdge — B5 (705nm), sensitive to chlorophyll and canopy structure
//
// INPUTS:
//   - AOI        : projects/concise-orb-492302-p8/assets/bhutan
//   - Collection : COPERNICUS/S2_SR_HARMONIZED (Surface Reflectance, Level-2A)
//   - Season     : Oct 2020 – Apr 2021 (dry/winter season → minimal cloud cover)
//
// OUTPUTS (saved to Google Drive → Forest_Carbon_Bhutan/):
//   - sentinel2_ndvi_30m.tif     → data/rasters/Sentinel-2/NDVI/
//   - sentinel2_rededge_30m.tif  → data/rasters/Sentinel-2/RedEdge/
//
// BANDS USED:
//   B4  (665nm, Red,  10m native) — NDVI denominator
//   B5  (705nm, RedEdge, 20m)    — direct RedEdge output
//   B8  (842nm, NIR,  10m native) — NDVI numerator
//   SCL (Scene Classification Layer) — cloud masking
//
// UNITS:
//   NDVI    : dimensionless, -1 to 1 (healthy forest typically 0.6–0.9)
//   RedEdge : surface reflectance, 0–1 (raw DN / 10000)
//
// RESOLUTION: 30m export (resampled from 10/20m native)
//
// NOTES:
//   - S2_SR_HARMONIZED harmonises older S2A/B processing baselines (offset fix)
//   - Cloud mask uses SCL classes: 4=vegetation, 5=bare soil, 6=water → keep
//     Classes 8,9,10,11 (cloud shadows, clouds, snow) are masked
//   - Dry season (Oct–Apr) chosen to minimise monsoon cloud cover over Bhutan
//   - Median composite reduces remaining cloud artefacts
//   - To change season, update DATE_START / DATE_END below
// =============================================================================

// -----------------------------------------------------------------------------
// 1. CONFIGURATION
// -----------------------------------------------------------------------------

var AOI           = ee.FeatureCollection('projects/concise-orb-492302-p8/assets/bhutan');
var EXPORT_FOLDER = 'Forest_Carbon_Bhutan';
var DATE_START    = '2020-10-01';  // Dry season start
var DATE_END      = '2021-04-30';  // Dry season end
var CLOUD_MAX     = 20;            // Max scene cloud cover % (pre-filter)
var EXPORT_SCALE  = 30;            // metres

Map.centerObject(AOI, 7);

// -----------------------------------------------------------------------------
// 2. CLOUD MASKING FUNCTION (using SCL band)
// -----------------------------------------------------------------------------

function maskS2clouds(img) {
  var scl  = img.select('SCL');
  // Keep: 4 (vegetation), 5 (bare soil), 6 (water), 7 (unclassified)
  // Mask: 1 (saturated), 2 (dark pixels), 3 (cloud shadow),
  //       8,9,10 (clouds), 11 (snow/ice)
  var mask = scl.eq(4).or(scl.eq(5)).or(scl.eq(6)).or(scl.eq(7));
  return img.updateMask(mask);
}

// -----------------------------------------------------------------------------
// 3. LOAD AND FILTER SENTINEL-2 COLLECTION
// -----------------------------------------------------------------------------

var s2 = ee.ImageCollection('COPERNICUS/S2_SR_HARMONIZED')
  .filterDate(DATE_START, DATE_END)
  .filterBounds(AOI)
  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', CLOUD_MAX))
  .map(maskS2clouds);

print('Sentinel-2 scene count after filtering:', s2.size());

// -----------------------------------------------------------------------------
// 4. COMPUTE NDVI COMPOSITE (median)
// -----------------------------------------------------------------------------

var ndvi = s2.map(function(img) {
  return img.normalizedDifference(['B8', 'B4']).rename('NDVI');
}).median().clip(AOI);

Map.addLayer(ndvi, {min: 0, max: 1, palette: ['#ffffcc','#78c679','#005a32']},
  'Sentinel-2 NDVI (median)');

// -----------------------------------------------------------------------------
// 5. COMPUTE RED EDGE COMPOSITE (median, scaled to 0-1)
// -----------------------------------------------------------------------------
// B5 native resolution = 20m; resampled to 30m on export
// Divide by 10000 to convert from DN to surface reflectance [0, 1]

var rededge = s2.select('B5').median().divide(10000).clip(AOI).rename('RedEdge_B5');

Map.addLayer(rededge, {min: 0, max: 0.3, palette: ['white','#d95f02','#7570b3']},
  'Sentinel-2 RedEdge B5 (median)', false);

// -----------------------------------------------------------------------------
// 6. EXPORT TO GOOGLE DRIVE
// -----------------------------------------------------------------------------

Export.image.toDrive({
  image          : ndvi,
  description    : 'sentinel2_ndvi_30m',
  folder         : EXPORT_FOLDER,
  fileNamePrefix : 'sentinel2_ndvi_30m',
  region         : AOI.geometry().bounds(),
  scale          : EXPORT_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e13
});

Export.image.toDrive({
  image          : rededge,
  description    : 'sentinel2_rededge_30m',
  folder         : EXPORT_FOLDER,
  fileNamePrefix : 'sentinel2_rededge_30m',
  region         : AOI.geometry().bounds(),
  scale          : EXPORT_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e13
});

print('2 Sentinel-2 export tasks created. Go to Tasks tab and click Run on each.');
print('Note: Sentinel-2 exports at 30m are large — may take 30-60 min to complete.');
