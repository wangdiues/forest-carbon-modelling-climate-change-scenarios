// =============================================================================
// GEE Script 10 — GEDI Canopy Height to 500 m Export (Bhutan)
// Project  : Bhutan Forest Carbon Modelling
// Updated  : 2026-04-14
// =============================================================================
//
// PURPOSE
//   Export GEDI canopy top height for Bhutan from Google Earth Engine
//   at both native raster scale and 500 m model-grid scale.
//
// DATA SOURCE
//   Official GEE dataset:
//   LARSE/GEDI/GEDI02_A_002_MONTHLY
//
// SCIENTIFIC NOTES
//   - GEDI L2A monthly raster is available in GEE from 2019-03-25 to 2024-12-01.
//   - RH98 is used here as canopy top height.
//   - Bhutan falls within GEDI's global observation zone.
//   - GEDI is sampled, not wall-to-wall, so aggregation to 500 m is recommended.
//
// =============================================================================


// ─────────────────────────────────────────────────────────────────────────────
// 0. CONFIGURATION
// ─────────────────────────────────────────────────────────────────────────────

var AOI_ASSET     = 'projects/concise-orb-492302-p8/assets/bhutan';
var EXPORT_FOLDER = 'Bhutan_Carbon_GEE';
var EXPORT_CRS    = 'EPSG:32646';

// Use full recent period for stable aggregation
var START_DATE = '2019-04-01';
var END_DATE   = '2024-12-01';

// Height metric
var HEIGHT_BAND = 'rh98';

// Native GEDI raster export scale.
// GEDI footprints are ~25 m, but the rasterized monthly layer is gridded.
// Use 25 m export only if you really need it; 100 m is usually more stable.
var EXPORT_SCALE_NATIVE = 100;
var EXPORT_SCALE_500M   = 500;

var AOI = ee.FeatureCollection(AOI_ASSET);
var region = AOI.geometry();

Map.centerObject(AOI, 7);


// ─────────────────────────────────────────────────────────────────────────────
// 1. LOAD GEDI MONTHLY RASTER COLLECTION
// ─────────────────────────────────────────────────────────────────────────────

var gediCol = ee.ImageCollection('LARSE/GEDI/GEDI02_A_002_MONTHLY')
  .filterBounds(region)
  .filterDate(START_DATE, END_DATE);

print('GEDI monthly collection:', gediCol);
print('GEDI monthly image count:', gediCol.size());
print('First GEDI image bands:', ee.Image(gediCol.first()).bandNames());


// ─────────────────────────────────────────────────────────────────────────────
// 2. BUILD QUALITY-MASKED RH98 COLLECTION
// ─────────────────────────────────────────────────────────────────────────────
//
// The monthly raster product includes quality-related bands.
// Exact band presence can vary by product version, so this helper applies
// masks only when the relevant bands are present.

function maskGedi(img) {
  var bands = img.bandNames();

  var out = img.select([HEIGHT_BAND]).rename('canopy_h_m');

  // Quality flag
  out = ee.Image(ee.Algorithms.If(
    bands.contains('quality_flag'),
    out.updateMask(img.select('quality_flag').eq(1)),
    out
  ));

  // Degrade flag
  out = ee.Image(ee.Algorithms.If(
    bands.contains('degrade_flag'),
    out.updateMask(img.select('degrade_flag').eq(0)),
    out
  ));

  // Sensitivity threshold
  out = ee.Image(ee.Algorithms.If(
    bands.contains('sensitivity'),
    out.updateMask(img.select('sensitivity').gte(0.9)),
    out
  ));

  return out.clip(region).copyProperties(img, img.propertyNames());
}

var gediRH = gediCol.map(maskGedi);


// -----------------------------------------------------------------------------
// 3. TEMPORAL COMPOSITE
// -----------------------------------------------------------------------------

var canopyNative = gediRH.median().rename('GEDI_RH98_m').clip(region);

// Define projection explicitly (CRITICAL FIX)
var proj = ee.Projection(EXPORT_CRS).atScale(100);

// Assign projection
canopyNative = canopyNative.setDefaultProjection(proj);


// -----------------------------------------------------------------------------
// 4. AGGREGATE TO 500 m
// -----------------------------------------------------------------------------

var canopy500m = canopyNative
  .reduceResolution({
    reducer: ee.Reducer.mean(),
    maxPixels: 1024
  })
  .reproject({
    crs: EXPORT_CRS,
    scale: 500
  })
  .rename('GEDI_RH98_m');


// ─────────────────────────────────────────────────────────────────────────────
// 5. OPTIONAL SUPPORTING LAYERS
// ─────────────────────────────────────────────────────────────────────────────

// Count of valid monthly observations contributing to the composite
var obsCount = gediRH.count().rename('GEDI_obs_count');

// Standard deviation across monthly RH98 composites
var canopySd = gediRH.reduce(ee.Reducer.stdDev()).rename('GEDI_RH98_sd_m');


// 500 m versions
var obsCount500m = obsCount
  .reduceResolution({
    reducer: ee.Reducer.mean(),
    maxPixels: 1024
  })
  .rename('GEDI_obs_count');

var canopySd500m = canopySd
  .reduceResolution({
    reducer: ee.Reducer.mean(),
    maxPixels: 1024
  })
  .rename('GEDI_RH98_sd_m');


// ─────────────────────────────────────────────────────────────────────────────
// 6. VISUALISATION
// ─────────────────────────────────────────────────────────────────────────────

var heightPalette = [
  'f7fcf5', 'e5f5e0', 'c7e9c0', 'a1d99b',
  '74c476', '41ab5d', '238b45', '005a32'
];

Map.addLayer(
  canopyNative,
  {min: 0, max: 40, palette: heightPalette},
  'GEDI RH98 canopy height (native)',
  true
);

Map.addLayer(
  canopy500m,
  {min: 0, max: 40, palette: heightPalette},
  'GEDI RH98 canopy height (500m)',
  false
);

Map.addLayer(
  canopySd,
  {min: 0, max: 10},
  'GEDI RH98 SD (native)',
  false
);

Map.addLayer(
  obsCount,
  {min: 1, max: 24},
  'GEDI observation count (native)',
  false
);


// ─────────────────────────────────────────────────────────────────────────────
// 7. EXPORTS
// ─────────────────────────────────────────────────────────────────────────────

// Native-resolution composite
Export.image.toDrive({
  image: canopyNative,
  description: 'Bhutan_GEDI_RH98_2019_2024_native',
  folder: EXPORT_FOLDER,
  fileNamePrefix: 'Bhutan_GEDI_RH98_2019_2024_native',
  region: region,
  scale: EXPORT_SCALE_NATIVE,
  crs: EXPORT_CRS,
  maxPixels: 1e13
});

// 500 m model-grid composite
Export.image.toDrive({
  image: canopy500m,
  description: 'Bhutan_GEDI_RH98_2019_2024_500m',
  folder: EXPORT_FOLDER,
  fileNamePrefix: 'Bhutan_GEDI_RH98_2019_2024_500m',
  region: region,
  scale: EXPORT_SCALE_500M,
  crs: EXPORT_CRS,
  maxPixels: 1e13
});

// Native-resolution SD
Export.image.toDrive({
  image: canopySd,
  description: 'Bhutan_GEDI_RH98_SD_2019_2024_native',
  folder: EXPORT_FOLDER,
  fileNamePrefix: 'Bhutan_GEDI_RH98_SD_2019_2024_native',
  region: region,
  scale: EXPORT_SCALE_NATIVE,
  crs: EXPORT_CRS,
  maxPixels: 1e13
});

// 500 m SD
Export.image.toDrive({
  image: canopySd500m,
  description: 'Bhutan_GEDI_RH98_SD_2019_2024_500m',
  folder: EXPORT_FOLDER,
  fileNamePrefix: 'Bhutan_GEDI_RH98_SD_2019_2024_500m',
  region: region,
  scale: EXPORT_SCALE_500M,
  crs: EXPORT_CRS,
  maxPixels: 1e13
});

// Native observation count
Export.image.toDrive({
  image: obsCount,
  description: 'Bhutan_GEDI_obsCount_2019_2024_native',
  folder: EXPORT_FOLDER,
  fileNamePrefix: 'Bhutan_GEDI_obsCount_2019_2024_native',
  region: region,
  scale: EXPORT_SCALE_NATIVE,
  crs: EXPORT_CRS,
  maxPixels: 1e13
});

// 500 m observation count
Export.image.toDrive({
  image: obsCount500m,
  description: 'Bhutan_GEDI_obsCount_2019_2024_500m',
  folder: EXPORT_FOLDER,
  fileNamePrefix: 'Bhutan_GEDI_obsCount_2019_2024_500m',
  region: region,
  scale: EXPORT_SCALE_500M,
  crs: EXPORT_CRS,
  maxPixels: 1e13
});

print('GEDI exports created. Go to Tasks tab and click Run.');
print('Outputs will be written to folder: ' + EXPORT_FOLDER);
