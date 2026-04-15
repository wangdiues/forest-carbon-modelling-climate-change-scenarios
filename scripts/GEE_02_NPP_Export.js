// =============================================================================
// GEE Script 02 — MODIS NPP Annual Export (2014–2024)
// Project  : Bhutan Forest Carbon Modelling
// Author   : Forest Carbon Team
// Updated  : 2026-04-11
// =============================================================================
//
// PURPOSE:
//   Export 11 annual MODIS NPP rasters (2014–2024) clipped to Bhutan's forest
//   pixels. Used in the NPP trend analysis stage of the pipeline.
//
// INPUTS:
//   - AOI       : projects/concise-orb-492302-p8/assets/bhutan
//   - Collection: MODIS/061/MOD17A3HGF (annual, 500m, Npp band)
//   - Forest mask derived from Hansen treecover2000 >= 10%
//     (LCMP-based mask not needed — Hansen gives sufficient forest filtering)
//
// OUTPUTS (saved to Google Drive → Forest_Carbon_Bhutan_NPP/):
//   - NPP_Bhutan_2014.tif … NPP_Bhutan_2024.tif
//   → data/rasters/NPP_2014-2024/NPP_Bhutan_{year}.tif
//
// UNITS:
//   - Raw Npp band unit: kg C / m² (scale factor 0.0001)
//   - After conversion: g C / m² / year
//
// RESOLUTION: 500m (native MODIS MOD17 projection)
//
// NOTES:
//   - MOD17A3HGF is the gap-filled annual NPP product (HGF = hole-filled)
//   - Forest mask threshold: treecover2000 >= 10% (Hansen GFC)
//   - Non-forest and water pixels are masked (NoData in output)
//   - To change threshold, edit FOREST_COVER_MIN below
// =============================================================================

// -----------------------------------------------------------------------------
// 1. CONFIGURATION
// -----------------------------------------------------------------------------

var AOI              = ee.FeatureCollection('projects/concise-orb-492302-p8/assets/bhutan');
var EXPORT_FOLDER    = 'Forest_Carbon_Bhutan';  // same folder as all other scripts
var START_YEAR       = 2014;
var END_YEAR         = 2024;
var FOREST_COVER_MIN = 10;  // % tree cover threshold for forest mask

// Export at 500m in WGS84 — avoids MODIS sinusoidal CRS parsing errors
var MODIS_SCALE = 500;

Map.centerObject(AOI, 7);

// -----------------------------------------------------------------------------
// 2. FOREST MASK (Hansen treecover2000)
// -----------------------------------------------------------------------------

var forestMask = ee.Image('UMD/hansen/global_forest_change_2023_v1_11')
  .select('treecover2000')
  .gte(FOREST_COVER_MIN)
  .clip(AOI);

Map.addLayer(forestMask.selfMask(), {palette: ['green']}, 'Forest Mask', false);

// -----------------------------------------------------------------------------
// 3. LOAD MODIS NPP COLLECTION
// -----------------------------------------------------------------------------

var nppCol = ee.ImageCollection('MODIS/061/MOD17A3HGF')
  .filterDate(START_YEAR + '-01-01', END_YEAR + '-12-31')
  .filterBounds(AOI)
  .select('Npp');

// -----------------------------------------------------------------------------
// 4. PROCESS AND EXPORT EACH YEAR
// -----------------------------------------------------------------------------

var years = ee.List.sequence(START_YEAR, END_YEAR);

years.evaluate(function(yearList) {
  yearList.forEach(function(year) {

    // Get the single annual image for this year
    var annualNPP = nppCol
      .filter(ee.Filter.calendarRange(year, year, 'year'))
      .first();

    // Apply scale factor: raw (kg C/m²) × 0.0001 × 1000 → g C/m²/yr
    var nppProcessed = annualNPP
      .multiply(0.0001).multiply(1000)
      .updateMask(forestMask)
      .clip(AOI)
      .rename('NPP_gC_m2_yr')
      .set('year', year);

    Export.image.toDrive({
      image          : nppProcessed,
      description    : 'NPP_Bhutan_' + year,
      folder         : EXPORT_FOLDER,
      fileNamePrefix : 'NPP_Bhutan_' + year,
      region         : AOI.geometry().bounds(),
      scale          : MODIS_SCALE,
      crs            : 'EPSG:4326',
      maxPixels      : 1e10
    });
  });

  print('NPP export tasks created for years ' + START_YEAR + '–' + END_YEAR);
  print('Go to Tasks tab and click Run on each of the ' +
    (END_YEAR - START_YEAR + 1) + ' tasks.');
});

// Preview latest year on map
var npp2024 = nppCol.filter(ee.Filter.calendarRange(2024, 2024, 'year')).first()
  .multiply(0.0001).multiply(1000).updateMask(forestMask).clip(AOI);
Map.addLayer(npp2024, {
  min: 200, max: 1500,
  palette: ['#a50026','#f46d43','#fee08b','#d9ef8b','#66bd63','#006837']
}, 'NPP 2024 (g C/m²/yr)');
