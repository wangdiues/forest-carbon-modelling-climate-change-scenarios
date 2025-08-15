
// MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)
// SECTION: 3.4 Aboveground Biomass (AGB) Estimation
// GEE Script: Prepare and Export AGB and EVI Data
// Author: Gemini
// Date: 2025-07-22

//----------------------------------------------------------------------------------
// 1. SETUP & AOI
//----------------------------------------------------------------------------------

// Define Area of Interest (AOI): Bhutan
// Using the LSIB dataset for country boundaries.
var aoi = ee.FeatureCollection("USDOS/LSIB_SIMPLE/2017")
  .filter(ee.Filter.eq('country_na', 'Bhutan'));

// Center the map on Bhutan
Map.centerObject(aoi, 7);
Map.addLayer(aoi, {color: 'gray'}, 'Bhutan Boundary', false);

// Define projection and scale for all outputs to ensure alignment.
// MODIS sinusoidal projection, 500m resolution.
var modisScale = 500;
var modisProjection = ee.ImageCollection('MODIS/061/MOD13Q1').first().projection();


//----------------------------------------------------------------------------------
// 2. LOAD & PROCESS AGB DATA (2014 & 2020)
//----------------------------------------------------------------------------------

// Load the ESA CCI Biomass collection.
// It contains annual AGB estimates. We select the bands for 2014 and 2020.
var esaCciBiomass = ee.Image('projects/esg-satelite-data/assets/esa-cci-biomass/global_biomass_2010_2020')
    .select(['agb_2014', 'agb_2020']);

// Resample the AGB data to match the 500m MODIS resolution.
// This uses a bilinear resampling method and reprojects to the MODIS grid.
var agbResampled = esaCciBiomass
  .resample('bilinear')
  .reproject({
    crs: modisProjection,
    scale: modisScale
  });

// Clip the resampled AGB rasters to the Bhutan boundary.
var agb2014 = agbResampled.select('agb_2014').clip(aoi);
var agb2020 = agbResampled.select('agb_2020').clip(aoi);

// Add AGB layers to the map for visualization.
var agbVisParams = {min: 0, max: 250, palette: ['#d9f0a3', '#addd8e', '#78c679', '#41ab5d', '#238443', '#005a32']};
Map.addLayer(agb2014, agbVisParams, 'AGB 2014 (t/ha)', false);
Map.addLayer(agb2020, agbVisParams, 'AGB 2020 (t/ha)', false);


//----------------------------------------------------------------------------------
// 3. LOAD & PROCESS EVI DATA (2014-2020)
//----------------------------------------------------------------------------------

// Load MODIS EVI data for the specified time range.
var eviCollection = ee.ImageCollection('MODIS/061/MOD13Q1')
  .filterDate('2014-01-01', '2020-12-31')
  .select('EVI');

// Calculate the mean EVI for the baseline years 2014 and 2020.
var evi2014 = eviCollection.filterDate('2014-01-01', '2014-12-31').mean().clip(aoi);
var evi2020 = eviCollection.filterDate('2020-01-01', '2020-12-31').mean().clip(aoi);

// The EVI values are scaled by 0.0001. We apply this scaling factor.
var scaleFactor = 0.0001;
var evi2014_scaled = evi2014.multiply(scaleFactor);
var evi2020_scaled = evi2020.multiply(scaleFactor);

// Calculate the annual EVI trend using a linear regression.
// This adds a 'time' band to each image representing the years since 2014.
var eviWithTime = eviCollection.map(function(image) {
  var year = ee.Image.constant(image.date().get('year')).toFloat().subtract(2014);
  return image.addBands(year.rename('time').float());
});

// The reducer calculates the slope of the EVI vs. time relationship.
var eviTrend = eviWithTime.select(['time', 'EVI']).reduce(ee.Reducer.linearFit());

// The output is a two-band image: 'scale' (slope) and 'offset' (intercept).
// We need the slope, which represents the annual change in EVI (ΔEVI).
var eviSlope = eviTrend.select('scale').multiply(scaleFactor).clip(aoi); // Scale the slope as well

// Add EVI layers to the map for visualization.
var eviVisParams = {min: 0, max: 0.8, palette: ['#FEF9E7', '#F7DC6F', '#82E0AA', '#2ECC71', '#1D8348']};
Map.addLayer(evi2014_scaled, eviVisParams, 'Mean EVI 2014', false);
Map.addLayer(evi2020_scaled, eviVisParams, 'Mean EVI 2020', false);
Map.addLayer(eviSlope, {min: -0.01, max: 0.01, palette: ['red', 'white', 'green']}, 'EVI Slope (ΔEVI/yr)', false);


//----------------------------------------------------------------------------------
// 4. EXPORT DATA TO GOOGLE DRIVE
//----------------------------------------------------------------------------------

// Define export parameters for each raster.
// The data will be saved in a folder named 'Forest_Carbon_Bhutan'.
var exportFolder = 'Forest_Carbon_Bhutan';

// Export AGB 2014
Export.image.toDrive({
  image: agb2014,
  description: 'AGB_2014_500m',
  folder: exportFolder,
  fileNamePrefix: 'AGB_2014_500m',
  region: aoi.geometry(),
  scale: modisScale,
  crs: modisProjection.crs(),
  maxPixels: 1e10
});

// Export AGB 2020
Export.image.toDrive({
  image: agb2020,
  description: 'AGB_2020_500m',
  folder: exportFolder,
  fileNamePrefix: 'AGB_2020_500m',
  region: aoi.geometry(),
  scale: modisScale,
  crs: modisProjection.crs(),
  maxPixels: 1e10
});

// Export Mean EVI 2014
Export.image.toDrive({
  image: evi2014_scaled,
  description: 'EVI_mean_2014_500m',
  folder: exportFolder,
  fileNamePrefix: 'EVI_mean_2014_500m',
  region: aoi.geometry(),
  scale: modisScale,
  crs: modisProjection.crs(),
  maxPixels: 1e10
});

// Export Mean EVI 2020
Export.image.toDrive({
  image: evi2020_scaled,
  description: 'EVI_mean_2020_500m',
  folder: exportFolder,
  fileNamePrefix: 'EVI_mean_2020_500m',
  region: aoi.geometry(),
  scale: modisScale,
  crs: modisProjection.crs(),
  maxPixels: 1e10
});

// Export EVI Slope (Annual Trend)
Export.image.toDrive({
  image: eviSlope,
  description: 'EVI_slope_2014_2020_500m',
  folder: exportFolder,
  fileNamePrefix: 'EVI_slope_2014_2020_500m',
  region: aoi.geometry(),
  scale: modisScale,
  crs: modisProjection.crs(),
  maxPixels: 1e10
});
