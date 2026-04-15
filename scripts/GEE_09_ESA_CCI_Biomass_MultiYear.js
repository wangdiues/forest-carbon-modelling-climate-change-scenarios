// =============================================================================
// GEE Script 09 — ESA CCI AGB Multi-Year Export (Bhutan)
// Project  : Bhutan Forest Carbon Modelling
// Updated  : 2026-04-14
// =============================================================================
//
// PURPOSE
//   Export ESA CCI Above-Ground Biomass (AGB) for Bhutan for selected years
//   at both 100 m (native) and 500 m (model grid) directly from a GEE
//   community dataset, without manual download / GDAL / asset upload.
//
// DATA SOURCE
//   GEE community dataset:
//   projects/sat-io/open-datasets/ESA/ESA_CCI_AGB
//
// IMPORTANT
//   This is a community Earth Engine dataset, not part of the official
//   Google Earth Engine public catalog. If access fails in your account,
//   fall back to the manual CEDA download + private asset workflow.
//
// SCIENTIFIC NOTES
//   - ESA CCI Biomass provides AGB in Mg/ha at 100 m resolution.
//   - Annual snapshots available include 2007, 2010, 2015–2022 in v6.0.
//   - For temporal analysis, treat 2010 carefully because sensor inputs differ
//     from later years.
//
// =============================================================================


// ─────────────────────────────────────────────────────────────────────────────
// 0. CONFIGURATION
// ─────────────────────────────────────────────────────────────────────────────

var AOI_ASSET      = 'projects/concise-orb-492302-p8/assets/bhutan';
var EXPORT_FOLDER  = 'Bhutan_Carbon_GEE';
var EXPORT_CRS     = 'EPSG:32646';
var COMMUNITY_COLL = 'projects/sat-io/open-datasets/ESA/ESA_CCI_AGB';

// Years required for your current workflow
var YEARS = [2010, 2015, 2017, 2018, 2019];

var AOI = ee.FeatureCollection(AOI_ASSET);
var region = AOI.geometry();

Map.centerObject(AOI, 7);


// ─────────────────────────────────────────────────────────────────────────────
// 1. LOAD COLLECTION
// ─────────────────────────────────────────────────────────────────────────────

var agbCollection = ee.ImageCollection(COMMUNITY_COLL);
print('ESA CCI AGB collection:', agbCollection.limit(5));


// ─────────────────────────────────────────────────────────────────────────────
// 2. HELPERS
// ─────────────────────────────────────────────────────────────────────────────

// Try to detect the AGB band safely.
// Community datasets sometimes differ in band naming.
function getAgbBandName(img) {
  var bands = img.bandNames();
  var preferred = ee.List(['agb', 'AGB', 'b1']);
  var match = preferred.map(function(name) {
    name = ee.String(name);
    return ee.Algorithms.If(bands.contains(name), name, null);
  }).removeAll([null]);
  return ee.String(ee.List(match).get(0));
}

// Try to detect uncertainty / SD band if present.
function getSdBandName(img) {
  var bands = img.bandNames();
  var preferred = ee.List(['agb_sd', 'AGB_SD', 'sd', 'SD', 'b2']);
  var match = preferred.map(function(name) {
    name = ee.String(name);
    return ee.Algorithms.If(bands.contains(name), name, null);
  }).removeAll([null]);
  return ee.Algorithms.If(ee.List(match).size().gt(0), ee.String(ee.List(match).get(0)), null);
}

// Select image for a given year.
// This handles either a numeric 'year' property or a system index containing the year.
function getImageForYear(year) {
  year = ee.Number(year);

  var byYearProp = agbCollection.filter(ee.Filter.eq('year', year));
  var countYearProp = byYearProp.size();

  var selected = ee.Image(
    ee.Algorithms.If(
      countYearProp.gt(0),
      byYearProp.first(),
      agbCollection
        .filter(ee.Filter.stringContains('system:index', year.format()))
        .first()
    )
  );

  return selected;
}


// ─────────────────────────────────────────────────────────────────────────────
// 3. PROCESS EACH YEAR
// ─────────────────────────────────────────────────────────────────────────────

YEARS.forEach(function(year) {
  var rawImg = getImageForYear(year);
  var bandNames = rawImg.bandNames();

  print('Year ' + year + ' band names:', bandNames);
  print('Year ' + year + ' properties:', rawImg.toDictionary());

  var agbBand = getAgbBandName(rawImg);
  var sdBand = getSdBandName(rawImg);

  var agbRaw = rawImg
    .select([agbBand])
    .rename('AGB_Mgha')
    .updateMask(rawImg.select([agbBand]).neq(-9999))
    .clip(region);

  // Descriptive checks
  var stats = agbRaw.reduceRegion({
    reducer: ee.Reducer.minMax()
      .combine(ee.Reducer.mean(), '', true)
      .combine(ee.Reducer.percentile([10, 50, 90]), '', true),
    geometry: region,
    scale: 500,
    maxPixels: 1e9,
    bestEffort: true
  });
  print('ESA CCI AGB ' + year + ' stats (Mg/ha):', stats);

  var suspiciousPixels = agbRaw.eq(600).reduceRegion({
    reducer: ee.Reducer.sum(),
    geometry: region,
    scale: 500,
    maxPixels: 1e9,
    bestEffort: true
  });
  print('ESA CCI AGB ' + year + ' pixels == 600:', suspiciousPixels);

  var agb500m = agbRaw
    .resample('bilinear')
    .reproject({crs: EXPORT_CRS, scale: 500})
    .rename('AGB_Mgha');

  var palette = ['#ffffcc','#c7e9b4','#7fcdbb','#41b6c4','#1d91c0','#225ea8','#0c2c84'];

  Map.addLayer(agbRaw,  {min: 0, max: 350, palette: palette}, 'ESA AGB ' + year + ' 100m', false);
  Map.addLayer(agb500m, {min: 0, max: 350, palette: palette}, 'ESA AGB ' + year + ' 500m', false);

  Export.image.toDrive({
    image: agbRaw,
    description: 'Bhutan_ESA_AGB_' + year + '_100m',
    folder: EXPORT_FOLDER,
    fileNamePrefix: 'Bhutan_ESA_AGB_' + year + '_100m',
    region: region,
    scale: 100,
    crs: EXPORT_CRS,
    maxPixels: 1e13
  });

  Export.image.toDrive({
    image: agb500m,
    description: 'Bhutan_ESA_AGB_' + year + '_500m',
    folder: EXPORT_FOLDER,
    fileNamePrefix: 'Bhutan_ESA_AGB_' + year + '_500m',
    region: region,
    scale: 500,
    crs: EXPORT_CRS,
    maxPixels: 1e13
  });

  // Export SD only if an uncertainty band exists
  if (sdBand !== null) {
    var sdImage = rawImg
      .select([ee.String(sdBand)])
      .rename('AGB_SD_Mgha')
      .updateMask(rawImg.select([ee.String(sdBand)]).neq(-9999))
      .clip(region);

    Map.addLayer(sdImage, {min: 0, max: 100}, 'ESA AGB SD ' + year, false);

    Export.image.toDrive({
      image: sdImage,
      description: 'Bhutan_ESA_AGB_' + year + '_SD_100m',
      folder: EXPORT_FOLDER,
      fileNamePrefix: 'Bhutan_ESA_AGB_' + year + '_SD_100m',
      region: region,
      scale: 100,
      crs: EXPORT_CRS,
      maxPixels: 1e13
    });
  } else {
    print('No SD band found for year ' + year + ' — skipping uncertainty export.');
  }
});


// ─────────────────────────────────────────────────────────────────────────────
// 4. OPTIONAL TEMPORAL STACK AT 500 m
// ─────────────────────────────────────────────────────────────────────────────

var agbStack = null;

YEARS.forEach(function(year) {
  var rawImg = getImageForYear(year);
  var agbBand = getAgbBandName(rawImg);

  var img = rawImg
    .select([agbBand])
    .rename('AGB_' + year)
    .updateMask(rawImg.select([agbBand]).neq(-9999))
    .clip(region)
    .resample('bilinear')
    .reproject({crs: EXPORT_CRS, scale: 500});

  agbStack = agbStack === null ? img : agbStack.addBands(img);
});

Export.image.toDrive({
  image: agbStack,
  description: 'Bhutan_ESA_AGB_Stack_2010_2019',
  folder: EXPORT_FOLDER,
  fileNamePrefix: 'Bhutan_ESA_AGB_Stack_2010_2019',
  region: region,
  scale: 500,
  crs: EXPORT_CRS,
  maxPixels: 1e13
});
