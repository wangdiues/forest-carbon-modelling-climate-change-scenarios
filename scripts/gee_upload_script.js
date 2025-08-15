// Modified GEE Script: Using Uploaded ESA CCI Biomass Data
// After downloading and uploading biomass data to your GEE assets

//----------------------------------------------------------------------------------
// 1. SETUP & AOI (Same as before)
//----------------------------------------------------------------------------------

var aoi = ee.FeatureCollection("USDOS/LSIB_SIMPLE/2017")
  .filter(ee.Filter.eq('country_na', 'Bhutan'));

Map.centerObject(aoi, 7);
Map.addLayer(aoi, {color: 'gray'}, 'Bhutan Boundary', false);

var modisScale = 500;
var modisProjection = ee.ImageCollection('MODIS/061/MOD13Q1').first().projection();

//----------------------------------------------------------------------------------
// 2. LOAD UPLOADED BIOMASS DATA
//----------------------------------------------------------------------------------

// Replace these paths with your uploaded asset paths
// After you upload the downloaded NetCDF/GeoTIFF files to GEE Assets
var agb2010 = ee.Image('users/YOUR_USERNAME/bhutan_biomass_2010')  // Use as proxy for 2014
  .select('agb')  // Adjust band name as needed
  .clip(aoi);

var agb2020 = ee.Image('users/YOUR_USERNAME/bhutan_biomass_2020')
  .select('agb')  // Adjust band name as needed  
  .clip(aoi);

// If you only have 2020 data, create 2014 estimate using forest change
var hansenLoss = ee.Image('UMD/hansen/global_forest_change_2023_v1_11')
  .select('lossyear')
  .clip(aoi);

// Create 2014 biomass estimate by adding back biomass from areas lost between 2014-2020
var lossAfter2014 = hansenLoss.gte(15).and(hansenLoss.lte(20)); // Years 2015-2020 (Hansen uses 2-digit years)
var avgBiomassLoss = agb2020.multiply(0.3); // Assume 30% biomass loss in deforested areas

var agb2014 = agb2020.add(lossAfter2014.multiply(avgBiomassLoss));

// Resample to MODIS resolution
agb2014 = agb2014
  .resample('bilinear')
  .reproject({
    crs: modisProjection,
    scale: modisScale
  });

agb2020 = agb2020
  .resample('bilinear')  
  .reproject({
    crs: modisProjection,
    scale: modisScale
  });

// Visualization
var agbVisParams = {min: 0, max: 250, palette: ['#d9f0a3', '#addd8e', '#78c679', '#41ab5d', '#238443', '#005a32']};
Map.addLayer(agb2014, agbVisParams, 'AGB 2014 (t/ha)', false);
Map.addLayer(agb2020, agbVisParams, 'AGB 2020 (t/ha)', false);

//----------------------------------------------------------------------------------
// 3. ALTERNATIVE: Use Available Public Datasets
//----------------------------------------------------------------------------------

// If upload doesn't work, use these alternatives:

// Option A: Global Forest Biomass (Santoro et al.)
// var globalBiomass = ee.Image('users/santoro/Globbiomass_GEOCARBON_v3_0_L4')
//   .clip(aoi);

// Option B: NASA GEDI Biomass (2019-2021 data)
// var gediBiomass = ee.ImageCollection('LARSE/GEDI/GEDI04_A_002_MONTHLY')
//   .filterDate('2020-01-01', '2020-12-31')
//   .select('agbd')
//   .mean()
//   .clip(aoi);

// Option C: Forest Height to Biomass conversion
var forestHeight = ee.Image('users/potapovpeter/GFCH/GlobalForestCanopyHeight')
  .clip(aoi);

// Allometric equation: AGB = 0.5 * Height^2.5 (simplified)
var agbFromHeight = forestHeight.pow(2.5).multiply(0.5);

// Use height-based estimate if needed
// var agb2014 = agbFromHeight;
// var agb2020 = agbFromHeight;

//----------------------------------------------------------------------------------
// 4. EVI DATA (Same as original)
//----------------------------------------------------------------------------------

var eviCollection = ee.ImageCollection('MODIS/061/MOD13Q1')
  .filterDate('2014-01-01', '2020-12-31')
  .select('EVI');

var evi2014 = eviCollection.filterDate('2014-01-01', '2014-12-31').mean().clip(aoi);
var evi2020 = eviCollection.filterDate('2020-01-01', '2020-12-31').mean().clip(aoi);

var scaleFactor = 0.0001;
var evi2014_scaled = evi2014.multiply(scaleFactor);
var evi2020_scaled = evi2020.multiply(scaleFactor);

var eviWithTime = eviCollection.map(function(image) {
  var year = ee.Image.constant(image.date().get('year')).toFloat().subtract(2014);
  return image.addBands(year.rename('time').float());
});

var eviTrend = eviWithTime.select(['time', 'EVI']).reduce(ee.Reducer.linearFit());
var eviSlope = eviTrend.select('scale').multiply(scaleFactor).clip(aoi);

var eviVisParams = {min: 0, max: 0.8, palette: ['#FEF9E7', '#F7DC6F', '#82E0AA', '#2ECC71', '#1D8348']};
Map.addLayer(evi2014_scaled, eviVisParams, 'Mean EVI 2014', false);
Map.addLayer(evi2020_scaled, eviVisParams, 'Mean EVI 2020', false);
Map.addLayer(eviSlope, {min: -0.01, max: 0.01, palette: ['red', 'white', 'green']}, 'EVI Slope (ΔEVI/yr)', false);

//----------------------------------------------------------------------------------
// 5. EXPORT (Same as original)
//----------------------------------------------------------------------------------

var exportFolder = 'Forest_Carbon_Bhutan';

// Export all layers
[
  {image: agb2014, name: 'AGB_2014_500m'},
  {image: agb2020, name: 'AGB_2020_500m'},
  {image: evi2014_scaled, name: 'EVI_mean_2014_500m'},
  {image: evi2020_scaled, name: 'EVI_mean_2020_500m'},
  {image: eviSlope, name: 'EVI_slope_2014_2020_500m'}
].forEach(function(layer) {
  Export.image.toDrive({
    image: layer.image,
    description: layer.name,
    folder: exportFolder,
    fileNamePrefix: layer.name,
    region: aoi.geometry(),
    scale: modisScale,
    crs: modisProjection.crs(),
    maxPixels: 1e10
  });
});

print('Exports started. Check the Tasks tab to monitor progress.');
