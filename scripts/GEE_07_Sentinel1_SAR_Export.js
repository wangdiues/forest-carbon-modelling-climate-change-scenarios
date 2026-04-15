// =============================================================================
// GEE Script 07 — Sentinel-1 SAR Backscatter Export
// Project  : Bhutan Forest Carbon Modelling
// Author   : Forest Carbon Team
// Updated  : 2026-04-12
// =============================================================================
//
// PURPOSE:
//   Export Sentinel-1 C-band SAR backscatter composites (VV, VH, VH/VV ratio)
//   as additional predictor rasters for the ensemble AGB model.
//
//   SAR backscatter is complementary to Sentinel-2 optical bands because:
//     - Responds to woody stem volume and canopy structure (not just greenness)
//     - Works through cloud cover (critical for Bhutan's monsoon season)
//     - VH polarisation is particularly sensitive to canopy structure
//     - VH/VV cross-ratio reduces terrain effects and improves AGB correlation
//
// INPUTS:
//   - AOI        : projects/concise-orb-492302-p8/assets/bhutan
//   - Collection : COPERNICUS/S1_GRD (IW mode, dual-pol VV+VH)
//   - Season     : Full year 2020 (median composite minimises seasonal bias)
//
// OUTPUTS (saved to Google Drive → Forest_Carbon_Bhutan/):
//   - sentinel1_vv_30m.tif     → data/rasters/Sentinel-1/VV/
//   - sentinel1_vh_30m.tif     → data/rasters/Sentinel-1/VH/
//   - sentinel1_vhvv_30m.tif   → data/rasters/Sentinel-1/VHVV/
//
// UNITS:
//   VV, VH   : log10-scaled backscatter coefficient γ° (dB, typically -25 to 0)
//   VH/VV    : linear ratio (dimensionless, 0–1); higher = more volume scattering
//
// RESOLUTION: 30m export (Sentinel-1 IW native ~10m GRD, oversampled to 10m)
//
// NOTES:
//   - IW (Interferometric Wide) swath mode — only mode available globally
//   - ASCENDING passes only (consistent geometry across dates; terrain effects
//     differ between ascending/descending for high-relief Himalayan terrain)
//   - Terrain correction: GEE S1 GRD collection is already terrain-corrected
//     (geometric), but not radiometric terrain correction (RTC). For Bhutan's
//     steep terrain, RTC would improve results but is not available in GEE.
//   - After download, add to config/scenarios.yaml:
//       rasters:
//         sentinel_sar_vv:   data/rasters/Sentinel-1/VV/sentinel1_vv_30m.tif
//         sentinel_sar_vh:   data/rasters/Sentinel-1/VH/sentinel1_vh_30m.tif
//         sentinel_sar_vhvv: data/rasters/Sentinel-1/VHVV/sentinel1_vhvv_30m.tif
//   - Then add to config/scenarios.yaml:
//       modeling:
//         predictor_features: [ndvi, red_edge, elevation, slope, aspect, sar_vv, sar_vh]
//   - And add to ensemble_agb.py _predictor_stack():
//       "sar_vv":   config.resolve_path(config.rasters.sentinel_sar_vv),
//       "sar_vh":   config.resolve_path(config.rasters.sentinel_sar_vh),
// =============================================================================

// -----------------------------------------------------------------------------
// 1. CONFIGURATION
// -----------------------------------------------------------------------------

var AOI           = ee.FeatureCollection('projects/concise-orb-492302-p8/assets/bhutan');
var EXPORT_FOLDER = 'Forest_Carbon_Bhutan';
var DATE_START    = '2020-01-01';
var DATE_END      = '2020-12-31';
var EXPORT_SCALE  = 30;           // metres

Map.centerObject(AOI, 7);

// -----------------------------------------------------------------------------
// 2. LOAD AND FILTER SENTINEL-1 GRD
// -----------------------------------------------------------------------------

var s1 = ee.ImageCollection('COPERNICUS/S1_GRD')
  .filterDate(DATE_START, DATE_END)
  .filterBounds(AOI)
  // IW mode only (globally available)
  .filter(ee.Filter.eq('instrumentMode', 'IW'))
  // Require dual polarisation VV+VH
  .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VV'))
  .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
  // Ascending passes for geometric consistency over mountain terrain
  .filter(ee.Filter.eq('orbitProperties_pass', 'ASCENDING'))
  .select(['VV', 'VH']);

print('Sentinel-1 scene count (ascending IW VV+VH):', s1.size());

// -----------------------------------------------------------------------------
// 3. COMPUTE BACKSCATTER COMPOSITES
// -----------------------------------------------------------------------------
// Use median composite to reduce speckle and seasonal effects.
// Values are already in dB (log scale) from GEE's pre-processing.

var s1median = s1.median().clip(AOI);

var vv = s1median.select('VV').rename('SAR_VV_dB');
var vh = s1median.select('VH').rename('SAR_VH_dB');

// Cross-polarisation ratio in linear scale:
//   VH/VV = 10^((VH_dB - VV_dB)/10)
// Insensitive to overall radiometric bias; correlates with canopy structure
var vhvv = vh.subtract(vv).divide(10).pow(10).rename('SAR_VHVV_linear');

print('VV stats:',   vv.reduceRegion({reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(),'',true),
  geometry: AOI.geometry(), scale: 500, maxPixels: 1e8}));
print('VH stats:',   vh.reduceRegion({reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(),'',true),
  geometry: AOI.geometry(), scale: 500, maxPixels: 1e8}));
print('VH/VV stats:', vhvv.reduceRegion({reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(),'',true),
  geometry: AOI.geometry(), scale: 500, maxPixels: 1e8}));

// Visualise
Map.addLayer(vv,   {min: -25, max: 0,    palette: ['black','white']}, 'SAR VV (dB)');
Map.addLayer(vh,   {min: -30, max: -5,   palette: ['black','white']}, 'SAR VH (dB)', false);
Map.addLayer(vhvv, {min: 0,   max: 0.5,  palette: ['#f0f0f0','#31a354']}, 'VH/VV ratio', false);

// -----------------------------------------------------------------------------
// 4. EXPORT TO GOOGLE DRIVE
// -----------------------------------------------------------------------------

Export.image.toDrive({
  image          : vv,
  description    : 'sentinel1_vv_30m',
  folder         : EXPORT_FOLDER,
  fileNamePrefix : 'sentinel1_vv_30m',
  region         : AOI.geometry().bounds(),
  scale          : EXPORT_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e13
});

Export.image.toDrive({
  image          : vh,
  description    : 'sentinel1_vh_30m',
  folder         : EXPORT_FOLDER,
  fileNamePrefix : 'sentinel1_vh_30m',
  region         : AOI.geometry().bounds(),
  scale          : EXPORT_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e13
});

Export.image.toDrive({
  image          : vhvv,
  description    : 'sentinel1_vhvv_30m',
  folder         : EXPORT_FOLDER,
  fileNamePrefix : 'sentinel1_vhvv_30m',
  region         : AOI.geometry().bounds(),
  scale          : EXPORT_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e13
});

print('3 Sentinel-1 SAR export tasks created. Go to Tasks tab and click Run on each.');
print('Note: Exports at 30m — each file ~100-200 MB, allow 20-40 min per task.');
