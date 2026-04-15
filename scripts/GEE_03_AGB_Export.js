// =============================================================================
// GEE Script 03 — AGB 2014 & 2020 Export (ESA CCI v4.0 assets)
// Project  : Bhutan Forest Carbon Modelling
// Author   : Forest Carbon Team
// Updated  : 2026-04-12
// =============================================================================
//
// PURPOSE:
//   Export AGB rasters for 2014 and 2020 at 500m resolution.
//   Used as the primary biomass baseline in the AGB projection.
//
// INPUTS (required):
//   - AOI     : projects/concise-orb-492302-p8/assets/bhutan
//   - AGB2020 : projects/concise-orb-492302-p8/assets/AGB_2020_100m
//               (ESA CCI Biomass v4.0, 100m — already uploaded)
//   - Hansen  : UMD/hansen/global_forest_change_2023_v1_11
//
// INPUTS (optional upgrade — better AGB_2014 accuracy):
//   - AGB2017 : projects/concise-orb-492302-p8/assets/AGB_2017_100m
//               If this asset exists, it is used as the 2014 anchor instead
//               of AGB_2020 (closer in time → smaller correction uncertainty).
//               To obtain:
//                 1. Register free at https://cds.climate.copernicus.eu
//                 2. Download: ESACCI-BIOMASS-L4-AGB-MERGED-100m-2017-fv4.0.tif
//                    (dataset: "Biomass", variable: "Above-ground biomass", year 2017)
//                 3. Clip to Bhutan bbox (88.7,26.6,92.2,28.4) with GDAL:
//                    gdal_translate -projwin 88.7 28.4 92.2 26.6 \
//                      ESACCI-BIOMASS-L4-AGB-MERGED-100m-2017-fv4.0.tif AGB_2017_Bhutan.tif
//                 4. Upload AGB_2017_Bhutan.tif to GEE as asset AGB_2017_100m
//               Once uploaded, set USE_AGB2017_ANCHOR = true below and re-run.
//
// OUTPUTS (saved to Google Drive → Forest_Carbon_Bhutan/):
//   - AGB_2014_500m.tif  → data/rasters/AGB_2014_500m.tif
//   - AGB_2020_500m.tif  → data/rasters/AGB_2020_500m.tif
//
// AGB 2014 RECONSTRUCTION:
//   ESA CCI has no 2014 product. Two modes:
//
//   Mode A — AGB_2020 anchor (USE_AGB2017_ANCHOR = false, runs NOW):
//     AGB_2014 ≈ AGB_2020 + (Hansen loss 2015-2020 pixels × AGB_2020 × LOSS_FRACTION)
//     Limitation: 6-year extrapolation; AGB_2020 NaN propagates to AGB_2014.
//
//   Mode B — AGB_2017 anchor (USE_AGB2017_ANCHOR = true, requires upload):
//     AGB_2014 ≈ AGB_2017 + (Hansen loss 2015-2016 pixels × AGB_2017 × LOSS_FRACTION)
//     Advantage: 3-year extrapolation, AGB_2017 has better Bhutan coverage.
// =============================================================================

// -----------------------------------------------------------------------------
// 1. CONFIGURATION — edit here only
// -----------------------------------------------------------------------------

var AOI               = ee.FeatureCollection('projects/concise-orb-492302-p8/assets/bhutan');
var AGB2020_ASSET     = 'projects/concise-orb-492302-p8/assets/AGB_2020_100m';
var AGB2017_ASSET     = 'projects/concise-orb-492302-p8/assets/AGB_2017_100m';
var SELECT_BAND       = 'b1';    // band name in the uploaded GeoTIFFs
var LOSS_FRACTION     = 0.3;     // fraction of AGB removed in deforested pixels
var EXPORT_FOLDER     = 'Forest_Carbon_Bhutan';
var MODIS_SCALE       = 500;     // export resolution in metres

// Set to true only after uploading AGB_2017_100m to GEE (see instructions above).
// Set to false to run immediately using AGB_2020 as anchor (works right now).
var USE_AGB2017_ANCHOR = false;

Map.centerObject(AOI, 7);

// -----------------------------------------------------------------------------
// 2. LOAD AGB 2020 (always required)
// -----------------------------------------------------------------------------

var agb2020raw = ee.Image(AGB2020_ASSET).select(SELECT_BAND).clip(AOI);

print('AGB 2020 band:', agb2020raw.bandNames());
print('AGB 2020 stats (500m sample):', agb2020raw.reduceRegion({
  reducer  : ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry : AOI.geometry(),
  scale    : 500,
  maxPixels: 1e8
}));

// -----------------------------------------------------------------------------
// 3. SELECT ANCHOR AND LOSS YEAR RANGE
// -----------------------------------------------------------------------------

var anchorImage;    // the ESA CCI image used to anchor the reconstruction
var lossYearMin;    // Hansen lossyear lower bound (years to add back)
var lossYearMax;    // Hansen lossyear upper bound

if (USE_AGB2017_ANCHOR) {
  // Mode B — AGB_2017 anchor (upload required, better coverage for Bhutan)
  anchorImage = ee.Image(AGB2017_ASSET).select(SELECT_BAND).clip(AOI);
  lossYearMin = 15;  // 2015
  lossYearMax = 16;  // 2016  (step back 3 years to reach 2014)
  print('Anchor: AGB_2017 — stepping back 3 years (2015-2016 loss correction)');
  print('AGB 2017 stats:', anchorImage.reduceRegion({
    reducer  : ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
    geometry : AOI.geometry(),
    scale    : 500,
    maxPixels: 1e8
  }));
} else {
  // Mode A — AGB_2020 anchor (works immediately, no extra upload needed)
  anchorImage = agb2020raw;
  lossYearMin = 15;  // 2015
  lossYearMax = 20;  // 2020  (step back 6 years to reach 2014)
  print('Anchor: AGB_2020 — stepping back 6 years (2015-2020 loss correction)');
  print('To use the improved AGB_2017 anchor, upload the asset and set USE_AGB2017_ANCHOR = true');
}

// -----------------------------------------------------------------------------
// 4. RECONSTRUCT AGB 2014
// -----------------------------------------------------------------------------

var hansenLoss = ee.Image('UMD/hansen/global_forest_change_2023_v1_11')
  .select('lossyear')
  .clip(AOI);

// Pixels that lost forest between lossYearMin and lossYearMax
var lostPixels = hansenLoss.gte(lossYearMin).and(hansenLoss.lte(lossYearMax));

// Add back estimated lost biomass: AGB_2014 ≈ anchor + (loss mask × anchor × fraction)
var agb2014raw = anchorImage.add(
  lostPixels.multiply(anchorImage.multiply(LOSS_FRACTION))
);

print('AGB 2014 reconstruction stats:', agb2014raw.reduceRegion({
  reducer  : ee.Reducer.minMax().combine(ee.Reducer.mean(), '', true),
  geometry : AOI.geometry(),
  scale    : 500,
  maxPixels: 1e8
}));

// -----------------------------------------------------------------------------
// 5. RESAMPLE TO 500m AND VISUALISE
// -----------------------------------------------------------------------------

var agb2014 = agb2014raw.resample('bilinear').rename('AGB_2014_Mgha');
var agb2020 = agb2020raw.resample('bilinear').rename('AGB_2020_Mgha');

var agbVis = {min: 0, max: 250,
  palette: ['#d9f0a3','#addd8e','#78c679','#41ab5d','#238443','#005a32']};
Map.addLayer(agb2014, agbVis, 'AGB 2014 (Mg/ha)', false);
Map.addLayer(agb2020, agbVis, 'AGB 2020 (Mg/ha)');

// -----------------------------------------------------------------------------
// 6. EXPORT TO GOOGLE DRIVE
// -----------------------------------------------------------------------------

Export.image.toDrive({
  image          : agb2014,
  description    : 'AGB_2014_500m',
  fileNamePrefix : 'AGB_2014_500m',
  folder         : EXPORT_FOLDER,
  region         : AOI.geometry().bounds(),
  scale          : MODIS_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e10
});

Export.image.toDrive({
  image          : agb2020,
  description    : 'AGB_2020_500m',
  fileNamePrefix : 'AGB_2020_500m',
  folder         : EXPORT_FOLDER,
  region         : AOI.geometry().bounds(),
  scale          : MODIS_SCALE,
  crs            : 'EPSG:4326',
  maxPixels      : 1e10
});

print('2 AGB export tasks created (2014 and 2020). Go to Tasks tab and click Run.');
print('Current mode: ' + (USE_AGB2017_ANCHOR ? 'AGB_2017 anchor (improved)' : 'AGB_2020 anchor (default)'));
