

# MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)
# SECTION: 3.6 Ensemble Biomass Modeling (GEDI + Sentinel-2 + DEM)
# R Script: Random Forest and Ensemble AGB Estimation
# Author: Gemini
# Date: 2025-07-22

#----------------------------------------------------------------------------------
# 1. SETUP & LIBRARY LOADING
#----------------------------------------------------------------------------------

# Install necessary packages
packages <- c("terra", "sf", "randomForest", "dplyr", "readr", "rsample", "Metrics", "tmap")
new_packages <- packages[!(packages %in% installed.packages()["Package"])]
if(length(new_packages)) install.packages(new_packages)

# Load libraries
lapply(packages, library, character.only = TRUE)

#----------------------------------------------------------------------------------
# 2. DEFINE FILE PATHS AND DIRECTORIES
#----------------------------------------------------------------------------------

# Set base directory
base_dir <- "/mnt/f/Forest_Carbon_Sequestration"

# Input directories
data_dir_rasters <- file.path(base_dir, "data", "rasters")
data_dir_tables <- file.path(base_dir, "data")

# Output directories
output_dir_models <- file.path(base_dir, "outputs", "models")
output_dir_rasters <- file.path(base_dir, "outputs", "rasters")
output_dir_tables <- file.path(base_dir, "outputs", "tables")
output_dir_maps <- file.path(base_dir, "outputs", "maps")

# Create output directories if they don't exist
dir.create(output_dir_models, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_rasters, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_tables, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_maps, showWarnings = FALSE, recursive = TRUE)

# --- INPUT FILE PATHS --- (USER: VERIFY THESE FILENAMES)
# GEDI data (assuming a CSV with lat, lon, agb_gedi)
gedi_path <- file.path(data_dir_tables, "gedi_l2b_bhutan.csv")

# Predictor Rasters (assuming 30m resolution)
sentinel_ndvi_path <- file.path(data_dir_rasters, "sentinel2_ndvi_30m.tif")
sentinel_rededge_path <- file.path(data_dir_rasters, "sentinel2_rededge_30m.tif")
dem_path <- file.path(data_dir_rasters, "srtm_dem_30m.tif")
slope_path <- file.path(data_dir_rasters, "srtm_slope_30m.tif")
aspect_path <- file.path(data_dir_rasters, "srtm_aspect_30m.tif")

# ESA CCI Biomass for ensemble (resampled to 100m)
esa_agb_2020_path <- file.path(data_dir_rasters, "AGB_2020_100m.tif") # Assumed 100m version

#----------------------------------------------------------------------------------
# 3. LOAD AND PREPARE DATA
#----------------------------------------------------------------------------------

cat("Loading and preparing data...\n")

# Load GEDI data
if (!file.exists(gedi_path)) stop("GEDI data file not found!")
gedi_df <- read_csv(gedi_path)

# Convert GEDI data frame to a spatial object (sf)
gedi_sf <- st_as_sf(gedi_df, coords = c("lon", "lat"), crs = 4326)

# Load predictor rasters and stack them
predictor_paths <- c(sentinel_ndvi_path, sentinel_rededge_path, dem_path, slope_path, aspect_path)
if (!all(file.exists(predictor_paths))) stop("One or more predictor rasters not found!")
predictors_stack <- rast(predictor_paths)
names(predictors_stack) <- c("ndvi", "red_edge", "elevation", "slope", "aspect")

# Reproject GEDI points to match the raster CRS
gedi_sf_proj <- st_transform(gedi_sf, crs(predictors_stack))

# Extract raster values at GEDI point locations
extracted_values <- extract(predictors_stack, vect(gedi_sf_proj), df = TRUE)

# Combine GEDI AGB with extracted predictor values
training_data <- cbind(gedi_df, extracted_values) %>%
  select(-ID) %>% # remove terra's ID column
  na.omit() # Remove points where raster values could not be extracted

#----------------------------------------------------------------------------------
# 4. RANDOM FOREST MODELING WITH CROSS-VALIDATION
#----------------------------------------------------------------------------------

cat("Training Random Forest model with 10-fold cross-validation...\n")

# Prepare data for modeling
rf_data <- training_data %>% select(agb_gedi, ndvi, red_edge, elevation, slope, aspect)

# Set up 10-fold cross-validation
cv_folds <- vfold_cv(rf_data, v = 10)

# Initialize list to store model performance
performance_metrics <- list()

for (i in 1:10) {
  cat("  - Fold", i, "of 10...\n")
  
  # Get training and testing data for this fold
  train_data <- analysis(cv_folds$splits[[i]])
  test_data  <- assessment(cv_folds$splits[[i]])
  
  # Train the Random Forest model
  rf_model <- randomForest(
    formula = agb_gedi ~ .,
    data = train_data,
    ntree = 500,
    mtry = 3, # A common starting point is sqrt(number of predictors)
    importance = TRUE
  )
  
  # Make predictions on the test set
  predictions <- predict(rf_model, newdata = test_data)
  
  # Calculate and store metrics
  performance_metrics[[i]] <- data.frame(
    R2 = R2(predictions, test_data$agb_gedi),
    RMSE = RMSE(predictions, test_data$agb_gedi),
    MAE = MAE(predictions, test_data$agb_gedi)
  )
}

# Aggregate cross-validation results
cv_results <- do.call(rbind, performance_metrics)
cv_summary <- summarise_all(cv_results, list(mean = mean, sd = sd))

cat("--- CV Mean Performance ---\n")
print(cv_summary)

# Save CV results
write_csv(cv_summary, file.path(output_dir_tables, "rf_model_cv_performance.csv"))

# Train the final model on all data
cat("Training final RF model on all data...\n")
final_rf_model <- randomForest(agb_gedi ~ ., data = rf_data, ntree = 500, mtry = 3, importance = TRUE)

# Save the final model object
saveRDS(final_rf_model, file.path(output_dir_models, "final_rf_model.rds"))

#----------------------------------------------------------------------------------
# 5. SPATIAL PREDICTION AND ENSEMBLE MODELING
#----------------------------------------------------------------------------------

cat("Generating spatial prediction from RF model...\n")
# Predict AGB across the entire raster stack
agb_rf_prediction <- predict(predictors_stack, final_rf_model, na.rm = TRUE)

# Load ESA CCI AGB raster
if (!file.exists(esa_agb_2020_path)) stop("ESA AGB raster not found!")
esa_agb <- rast(esa_agb_2020_path)

# Align grids: Resample the RF prediction to match the ESA grid (100m)
cat("Aligning grids for ensemble...\n")
agb_rf_aligned <- resample(agb_rf_prediction, esa_agb, method = "bilinear")

# --- Ensemble Weighting ---
# For this example, we'll assume a hypothetical R² for the ESA data.
# In a real scenario, this would come from an independent validation of the ESA product.
r2_rf <- cv_summary$R2_mean
r2_esa <- 0.75 # Hypothetical R-squared for ESA CCI data

# Calculate weights
weight_rf <- r2_rf / (r2_rf + r2_esa)
weight_esa <- r2_esa / (r2_rf + r2_esa)

cat(paste("Ensemble Weights: RF Model =", round(weight_rf, 2), ", ESA CCI =", round(weight_esa, 2), "\n"))

# Create the weighted ensemble AGB map
agb_ensemble <- (agb_rf_aligned * weight_rf) + (esa_agb * weight_esa)
names(agb_ensemble) <- "AGB_Ensemble_100m"

#----------------------------------------------------------------------------------
# 6. EXPORT AND VISUALIZE RESULTS
#----------------------------------------------------------------------------------

cat("Exporting final ensemble AGB raster and map...\n")

# Export the final ensemble raster
writeRaster(
  agb_ensemble, 
  file.path(output_dir_rasters, "AGB_Ensemble_100m.tif"),
  overwrite = TRUE,
  gdal=c("COMPRESS=LZW")
)

# Create and save a map of the ensemble AGB
map_ensemble <- tm_shape(agb_ensemble) +
  tm_raster(title = "Ensemble AGB (t/ha)", palette = viridis::viridis(100), style = "cont") +
  tm_layout(
    main.title = "Ensemble AGB (GEDI/S2 + ESA CCI) for Bhutan",
    legend.outside = TRUE
  ) +
  tm_grid(lines = FALSE) +
  tm_compass(type = "arrow", position = c("right", "top")) +
  tm_scale_bar(position = c("left", "bottom"))

tmap_save(
  map_ensemble, 
  filename = file.path(output_dir_maps, "AGB_Ensemble_Map.png"),
  width = 297, height = 210, units = "mm", dpi = 500
)

cat("--- Script Finished ---\n")

