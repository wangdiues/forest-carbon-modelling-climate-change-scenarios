
// MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)
// SECTION: 3.8 Time-Series Net Primary Productivity (NPP) Trend Analysis
// GEE Script: Preprocess and Export Annual NPP Data
// Author: Gemini
// Date: 2025-07-22

//----------------------------------------------------------------------------------
// 1. SETUP & AOI
//----------------------------------------------------------------------------------

// Define Area of Interest (AOI): Bhutan
var aoi = ee.FeatureCollection("USDOS/LSIB_SIMPLE/2017")
  .filter(ee.Filter.eq('country_na', 'Bhutan'));
Map.centerObject(aoi, 7);

// Load LCMP data to create a forest mask.
// **USER: You may need to adjust the property and values to correctly select forests.**
// This example assumes forest classes are identifiable. Here, we assume they are not "Water" or "Snow/Glacier".
var lcmp = ee.FeatureCollection('users/your_user/lcmp_bhutan_shapefile'); // <-- USER: REPLACE WITH YOUR ASSET PATH
var forestMask = ee.Image(0).toByte().paint(lcmp, 1); // Create a mask from the feature collection

// Define projection and scale
var modisProjection = ee.ImageCollection('MODIS/061/MOD17A3HGF').first().projection();
var modisScale = 500;

//----------------------------------------------------------------------------------
// 2. LOAD & PROCESS NPP DATA (2014-2024)
//----------------------------------------------------------------------------------

// Load MODIS NPP data collection.
var nppCollection = ee.ImageCollection('MODIS/061/MOD17A3HGF')
  .filterDate('2014-01-01', '2024-12-31')
  .select('Npp');

// Define the years for the analysis
var years = ee.List.sequence(2014, 2024);

// Function to process each year's NPP image
var processNPP = function(year) {
  // Get the image for the specific year
  var annualNPP = nppCollection.filter(ee.Filter.calendarRange(year, year, 'year')).first();
  
  // Apply scale factor and convert units
  // Raw unit is kg*C/m^2. Scale factor is 0.0001.
  // Result is g*C/m^2/year (kg -> g = * 1000)
  var nppProcessed = annualNPP.multiply(0.0001).multiply(1000)
    .rename('NPP_gC_m2_yr');
    
  // Apply the forest mask and clip to AOI
  return nppProcessed.updateMask(forestMask).clip(aoi);
};

//----------------------------------------------------------------------------------
// 3. EXPORT ANNUAL NPP RASTERS
//----------------------------------------------------------------------------------

// Define export folder in your Google Drive
var exportFolder = 'Forest_Carbon_Bhutan_NPP';

// Loop through each year and export the processed NPP image
years.evaluate(function(yearList) {
  for (var i = 0; i < yearList.length; i++) {
    var year = yearList[i];
    var imageToExport = processNPP(year);
    
    Export.image.toDrive({
      image: imageToExport,
      description: 'NPP_Bhutan_' + year,
      folder: exportFolder,
      fileNamePrefix: 'NPP_Bhutan_' + year,
      region: aoi.geometry(),
      scale: modisScale,
      crs: modisProjection.crs(),
      maxPixels: 1e10
    });
  }
});

// Add an example layer to the map for visualization
var npp2024 = processNPP(2024);
var nppVisParams = {min: 200, max: 1500, palette: ['#a50026','#d73027','#f46d43','#fdae61','#fee08b','#ffffbf','#d9ef8b','#a6d96a','#66bd63','#1a9850','#006837']};
Map.addLayer(npp2024, nppVisParams, 'NPP 2024 (g C/m^2/yr)');
