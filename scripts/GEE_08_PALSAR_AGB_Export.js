// =============================================================================
// GEE Script 08 — JAXA PALSAR/ALOS Annual Mosaic AGB 2015 (FULL FIXED)
// Project  : Bhutan Forest Carbon Modelling
// Updated  : 2026-04-14
// =============================================================================

// -----------------------------------------------------------------------------
// 0. SETTINGS
// -----------------------------------------------------------------------------
var AOI = ee.FeatureCollection('projects/concise-orb-492302-p8/assets/bhutan');
var EXPORT_FOLDER = 'Forest_Carbon_Bhutan';
var YEAR = 2015;
var EXPORT_SCALE = 500;

// Allometric parameters
var ALLOM_A = Math.exp(2.64);
var ALLOM_B = 0.59;

// PALSAR calibration factor
var CF = -83.0;

// Optional forest mask threshold
var TREECOVER_THRESHOLD = 10;

Map.centerObject(AOI, 7);

// -----------------------------------------------------------------------------
// 1. LOAD PALSAR IMAGE
// -----------------------------------------------------------------------------
var palsar = ee.Image('JAXA/ALOS/PALSAR/YEARLY/SAR_EPOCH/' + YEAR).clip(AOI);

print('PALSAR image:', palsar);
print('PALSAR bands:', palsar.bandNames());

print('PALSAR ' + YEAR + ' HV DN stats:', palsar.select('HV').reduceRegion({
  reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry: AOI.geometry(),
  scale: 500,
  maxPixels: 1e9,
  bestEffort: true,
  tileScale: 4
}));

// -----------------------------------------------------------------------------
// 2. LOAD TREE COVER MASK SAFELY
// -----------------------------------------------------------------------------
var mod44bCol = ee.ImageCollection('MODIS/061/MOD44B')
  .filterDate(YEAR + '-01-01', YEAR + '-12-31')
  .filterBounds(AOI);

print('MOD44B image count for ' + YEAR + ':', mod44bCol.size());

var treecover = ee.Image(
  ee.Algorithms.If(
    mod44bCol.size().gt(0),
    mod44bCol.first().select('Percent_Tree_Cover').clip(AOI),
    ee.Image.constant(100).rename('Percent_Tree_Cover').clip(AOI)
  )
);

var forestMask = treecover.gt(TREECOVER_THRESHOLD);

// PALSAR QA mask: valid land pixels
var landMask = palsar.select('qa').eq(255);

// Final mask
var finalMask = forestMask.and(landMask);

Map.addLayer(treecover, {min: 0, max: 100}, 'Tree cover 2015', false);
Map.addLayer(forestMask.selfMask(), {palette: ['006400']}, 'Forest mask', false);
Map.addLayer(landMask.selfMask(), {palette: ['yellow']}, 'PALSAR land mask', false);

// -----------------------------------------------------------------------------
// 3. CONVERT DN TO BACKSCATTER
// -----------------------------------------------------------------------------
// gamma0_dB = 10 * log10(DN^2) - 83
// gamma0_linear = 10^(gamma0_dB / 10)

var hv_dn = palsar.select('HV').toFloat();

var hv_db = hv_dn.pow(2)
  .log10()
  .multiply(10)
  .add(CF)
  .rename('HV_gamma0_dB');

var hv_linear = ee.Image(10)
  .pow(hv_db.divide(10))
  .rename('HV_gamma0_linear');

print('HV gamma0 dB stats:', hv_db.reduceRegion({
  reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry: AOI.geometry(),
  scale: 500,
  maxPixels: 1e9,
  bestEffort: true,
  tileScale: 4
}));

print('HV gamma0 linear stats:', hv_linear.reduceRegion({
  reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry: AOI.geometry(),
  scale: 500,
  maxPixels: 1e9,
  bestEffort: true,
  tileScale: 4
}));

Map.addLayer(hv_db, {min: -25, max: -5}, 'HV gamma0 dB', false);

// -----------------------------------------------------------------------------
// 4. APPLY ALLOMETRY TO DERIVE AGB
// -----------------------------------------------------------------------------
var agb_palsar = hv_linear
  .pow(ALLOM_B)
  .multiply(ALLOM_A)
  .updateMask(finalMask)
  .max(0)
  .min(600)
  .rename('AGB_PALSAR_2015_Mg_ha');

print('AGB stats at 500 m:', agb_palsar.reduceRegion({
  reducer: ee.Reducer.minMax()
    .combine(ee.Reducer.mean(), '', true)
    .combine(ee.Reducer.percentile([10, 50, 90]), '', true),
  geometry: AOI.geometry(),
  scale: 500,
  crs: 'EPSG:4326',
  maxPixels: 1e9,
  bestEffort: true,
  tileScale: 4
}));

print('Pixels >= 599.9 Mg/ha:', agb_palsar.gte(599.9).reduceRegion({
  reducer: ee.Reducer.sum(),
  geometry: AOI.geometry(),
  scale: 500,
  crs: 'EPSG:4326',
  maxPixels: 1e9,
  bestEffort: true,
  tileScale: 4
}));

// -----------------------------------------------------------------------------
// 5. VISUALISATION
// -----------------------------------------------------------------------------
Map.addLayer(
  agb_palsar,
  {min: 0, max: 300, palette: ['d9f0a3', '78c679', '238443', '005a32']},
  'PALSAR AGB 2015 (Mg/ha)',
  true
);

// -----------------------------------------------------------------------------
// 6. EXPORT TO GOOGLE DRIVE
// -----------------------------------------------------------------------------
Export.image.toDrive({
  image: agb_palsar,
  description: 'PALSAR_AGB_2015_500m',
  folder: EXPORT_FOLDER,
  fileNamePrefix: 'PALSAR_AGB_2015_500m',
  region: AOI.geometry(),
  scale: EXPORT_SCALE,
  crs: 'EPSG:4326',
  maxPixels: 1e10
});

print('PALSAR AGB 2015 export task created. Go to Tasks tab and click Run.');
print('Output: ' + EXPORT_FOLDER + '/PALSAR_AGB_2015_500m.tif');
