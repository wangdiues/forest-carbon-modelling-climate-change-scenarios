// =============================================================================
// GEE Script 11 — Copernicus DEM GLO-30 Terrain Export (Bhutan)
// Project  : Bhutan Forest Carbon Modelling
// Updated  : 2026-04-14
// =============================================================================
//
// PURPOSE
//   Export elevation and terrain derivatives from Copernicus DEM GLO-30
//   at both 30 m (native) and 500 m (model grid, EPSG:32646).
//
// WHY COP-DEM OVER EXISTING SRTM
//   - Existing SRTM slope/aspect files are corrupt (all NaN values)
//   - COP-DEM GLO-30 has better vertical accuracy in steep Himalayan terrain
//     (±4 m vs ±16 m for SRTM) and fewer voids
//   - Native GEE collection — no manual download or upload required
//
// DATA SOURCE
//   COPERNICUS/DEM/GLO30  (30 m, global, ~2011 acquisition, void-filled)
//
// OUTPUTS  →  Google Drive / Bhutan_Carbon_GEE /
//   Bhutan_DEM_Elevation_{30m,500m}.tif          — elevation (m)
//   Bhutan_DEM_Slope_{30m,500m}.tif              — slope (degrees)
//   Bhutan_DEM_Aspect_{30m,500m}.tif             — aspect (degrees, 0=N)
//   Bhutan_DEM_TRI_{30m,500m}.tif                — Terrain Ruggedness Index (m)
//   Bhutan_DEM_Hillshade_{30m,500m}.tif          — hillshade (0-255)
//   Bhutan_DEM_TPI_{30m,500m}.tif                — Topographic Position Index (m)
//
// LOCAL PLACEMENT
//   data/rasters/Topography/
//
// =============================================================================


// ─────────────────────────────────────────────────────────────────────────────
// 0. CONFIGURATION
// ─────────────────────────────────────────────────────────────────────────────

var AOI_ASSET     = 'projects/concise-orb-492302-p8/assets/bhutan';
var EXPORT_FOLDER = 'Bhutan_Carbon_GEE';
var EXPORT_CRS    = 'EPSG:32646';

var AOI    = ee.FeatureCollection(AOI_ASSET);
var region = AOI.geometry();

Map.centerObject(AOI, 7);


// ─────────────────────────────────────────────────────────────────────────────
// 1. LOAD AND MOSAIC COP-DEM GLO-30
// ─────────────────────────────────────────────────────────────────────────────

var dem = ee.ImageCollection('COPERNICUS/DEM/GLO30')
  .filterBounds(region)
  .select('DEM')
  .mosaic()
  .clip(region)
  .rename('Elevation_m');

print('COP-DEM GLO-30 stats:', dem.reduceRegion({
  reducer : ee.Reducer.minMax()
              .combine(ee.Reducer.mean(), '', true)
              .combine(ee.Reducer.percentile([10, 25, 50, 75, 90]), '', true),
  geometry: region,
  scale   : 500,
  maxPixels: 1e9,
  bestEffort: true
}));


// ─────────────────────────────────────────────────────────────────────────────
// 2. TERRAIN DERIVATIVES
// ─────────────────────────────────────────────────────────────────────────────

var terrain = ee.Algorithms.Terrain(dem);

var slope     = terrain.select('slope').rename('Slope_deg');
var aspect    = terrain.select('aspect').rename('Aspect_deg');
var hillshade = terrain.select('hillshade').rename('Hillshade');

// Terrain Ruggedness Index — max–min elevation in 3×3 window
var focalMax = dem.focal_max({radius: 1, units: 'pixels', kernelType: 'square'});
var focalMin = dem.focal_min({radius: 1, units: 'pixels', kernelType: 'square'});
var tri = focalMax.subtract(focalMin).rename('TRI_m');

// Topographic Position Index — deviation from 5×5 neighbourhood mean
var focalMean5 = dem.focal_mean({radius: 2, units: 'pixels', kernelType: 'square'});
var tpi = dem.subtract(focalMean5).rename('TPI_m');

print('Slope stats:', slope.reduceRegion({
  reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry: region, scale: 500, maxPixels: 1e9, bestEffort: true
}));

print('Aspect stats:', aspect.reduceRegion({
  reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry: region, scale: 500, maxPixels: 1e9, bestEffort: true
}));

print('TRI stats:', tri.reduceRegion({
  reducer: ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry: region, scale: 500, maxPixels: 1e9, bestEffort: true
}));


// ─────────────────────────────────────────────────────────────────────────────
// 3. VISUALISATION
// ─────────────────────────────────────────────────────────────────────────────

Map.addLayer(dem,       {min: 100, max: 7000, palette: ['006837','1a9850','66bd63','fee08b','f46d43','d73027','a50026','ffffff']},
  'Elevation (m)', true);
Map.addLayer(slope,     {min: 0, max: 60, palette: ['ffffb2','fecc5c','fd8d3c','f03b20','bd0026']},
  'Slope (degrees)', false);
Map.addLayer(aspect,    {min: 0, max: 360},
  'Aspect (degrees)', false);
Map.addLayer(tri,       {min: 0, max: 200, palette: ['f7f7f7','cccccc','969696','636363','252525']},
  'TRI (m)', false);
Map.addLayer(tpi,       {min: -200, max: 200, palette: ['d73027','f46d43','fee090','ffffff','e0f3f8','74add1','313695']},
  'TPI (m)', false);
Map.addLayer(hillshade, {min: 0, max: 255},
  'Hillshade', false);


// ─────────────────────────────────────────────────────────────────────────────
// 4. EXPORT HELPER
// ─────────────────────────────────────────────────────────────────────────────

function exportLayer(img, name, scale) {
  Export.image.toDrive({
    image          : img.clip(region),
    description    : name,
    folder         : EXPORT_FOLDER,
    fileNamePrefix : name,
    region         : region,
    scale          : scale,
    crs            : EXPORT_CRS,
    maxPixels      : 1e13
  });
}


// ─────────────────────────────────────────────────────────────────────────────
// 5. EXPORTS — 30 m (native)
// ─────────────────────────────────────────────────────────────────────────────

exportLayer(dem,       'Bhutan_DEM_Elevation_30m',  30);
exportLayer(slope,     'Bhutan_DEM_Slope_30m',      30);
exportLayer(aspect,    'Bhutan_DEM_Aspect_30m',     30);
exportLayer(tri,       'Bhutan_DEM_TRI_30m',        30);
exportLayer(tpi,       'Bhutan_DEM_TPI_30m',        30);
exportLayer(hillshade, 'Bhutan_DEM_Hillshade_30m',  30);


// ─────────────────────────────────────────────────────────────────────────────
// 6. EXPORTS — 500 m (model grid)
// ─────────────────────────────────────────────────────────────────────────────

// Aggregate using mean (appropriate for continuous terrain variables)
function to500m(img) {
  return img
    .reduceResolution({reducer: ee.Reducer.mean(), maxPixels: 1024})
    .reproject({crs: EXPORT_CRS, scale: 500});
}

exportLayer(to500m(dem),       'Bhutan_DEM_Elevation_500m',  500);
exportLayer(to500m(slope),     'Bhutan_DEM_Slope_500m',      500);
exportLayer(to500m(aspect),    'Bhutan_DEM_Aspect_500m',     500);
exportLayer(to500m(tri),       'Bhutan_DEM_TRI_500m',        500);
exportLayer(to500m(tpi),       'Bhutan_DEM_TPI_500m',        500);
exportLayer(to500m(hillshade), 'Bhutan_DEM_Hillshade_500m',  500);


// ─────────────────────────────────────────────────────────────────────────────
// 7. NOTES
// ─────────────────────────────────────────────────────────────────────────────
//
// After downloading, place at:
//   data/rasters/Topography/Bhutan_DEM_Elevation_{30m,500m}.tif
//   data/rasters/Topography/Bhutan_DEM_Slope_{30m,500m}.tif
//   data/rasters/Topography/Bhutan_DEM_Aspect_{30m,500m}.tif
//   data/rasters/Topography/Bhutan_DEM_TRI_{30m,500m}.tif
//   data/rasters/Topography/Bhutan_DEM_TPI_{30m,500m}.tif
//   data/rasters/Topography/Bhutan_DEM_Hillshade_{30m,500m}.tif
//
// Variable roles in AGB modelling:
//   Elevation  → temperature/moisture gradient, forest type boundary
//   Slope      → soil stability, erosion, access (logging proxy)
//   Aspect     → solar radiation, moisture regime (N/NE = wetter = higher AGB)
//   TRI        → terrain roughness, inaccessibility (higher TRI → less disturbance)
//   TPI        → ridge/valley position (valleys = higher AGB)
//   Hillshade  → visual check only, not typically used as model predictor
//
// Aspect encoding note:
//   Raw aspect (0-360°) is circular — before using in linear models, transform:
//     Northness = cos(aspect_rad)   range [-1, 1]  (1 = north-facing)
//     Eastness  = sin(aspect_rad)   range [-1, 1]  (1 = east-facing)
//
// COP-DEM reference:
//   Copernicus DEM GLO-30, European Space Agency (2021)
//   https://doi.org/10.5270/ESA-c5d3d65
//
// =============================================================================

print('12 terrain export tasks created (6 layers × 2 scales).');
print('Go to Tasks tab → click Run for each.');
