

# MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)
# SECTION: 3.9 Validation and Accuracy Assessment
# R Script: Validation of Biomass Products with NFI Data
# Author: Gemini
# Date: 2025-07-22

#----------------------------------------------------------------------------------
# 1. SETUP & LIBRARY LOADING
#----------------------------------------------------------------------------------

# Install necessary packages
packages <- c("terra", "sf", "dplyr", "readr", "Metrics", "ggplot2", "ggpubr")
new_packages <- packages[!(packages %in% installed.packages()["Package"])]
if(length(new_packages)) install.packages(new_packages)

# Load libraries
lapply(packages, library, character.only = TRUE)

#----------------------------------------------------------------------------------
# 2. DEFINE FILE PATHS AND DIRECTORIES
#----------------------------------------------------------------------------------

# Base directory
base_dir <- "/mnt/f/Forest_Carbon_Sequestration"

# Input directories
data_dir_tables <- file.path(base_dir, "data")
outputs_dir_rasters <- file.path(base_dir, "outputs", "rasters")

# Output directories
output_dir_tables <- file.path(base_dir, "outputs", "tables")
output_dir_figures <- file.path(base_dir, "outputs", "figures")

# Create output directories
dir.create(output_dir_tables, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_figures, showWarnings = FALSE, recursive = TRUE)

# --- INPUT FILE PATHS --- (USER: VERIFY FILENAMES AND COLUMN NAMES)
# NFI plot data
nfi_path <- file.path(data_dir_tables, "NFI_plots.csv")

# Final Biomass Rasters (using the highest quality products)
agb_raster_path <- file.path(outputs_dir_rasters, "AGB_Ensemble_100m.tif")
# We need the BGB raster that corresponds to the ensemble AGB. We can load it if it was saved,
# or recalculate it as done in the carbon script. Let's assume it was saved as BGB_Ensemble_100m.tif
bgb_raster_path <- file.path(outputs_dir_rasters, "BGB_Ensemble_100m.tif") # <-- This needs to be created or verified

#----------------------------------------------------------------------------------
# 3. LOAD AND PREPARE DATA
#----------------------------------------------------------------------------------

cat("Loading NFI data and biomass rasters...\n")

# Load NFI plot data
if (!file.exists(nfi_path)) stop("NFI_plots.csv not found!")
nfi_df <- read_csv(nfi_path)

# Load biomass rasters
if (!file.exists(agb_raster_path)) stop("Ensemble AGB raster not found!")
if (!file.exists(bgb_raster_path)) stop("Ensemble BGB raster not found! Please run the Carbon script first or ensure it is named correctly.")

predicted_agb <- rast(agb_raster_path)
predicted_bgb <- rast(bgb_raster_path)

# Convert NFI data frame to a spatial object
# **USER: Ensure your column names for lon/lat are correct**
nfi_sf <- st_as_sf(nfi_df, coords = c("lon", "lat"), crs = 4326)

# Reproject NFI points to match the raster CRS
nfi_proj <- st_transform(nfi_sf, crs(predicted_agb))

# Extract predicted values at plot locations
cat("Extracting predicted biomass values at NFI plot locations...\n")
validation_data <- nfi_proj %>%
  mutate(
    AGB_predicted = terra::extract(predicted_agb, vect(.), df = FALSE)[,1],
    BGB_predicted = terra::extract(predicted_bgb, vect(.), df = FALSE)[,1]
  ) %>% 
  na.omit() # Remove plots that fall outside the raster extent

#----------------------------------------------------------------------------------
# 4. CALCULATE ACCURACY ASSESSMENT METRICS
#----------------------------------------------------------------------------------

cat("Calculating accuracy assessment metrics...\n")

# Define a function to calculate all metrics
calculate_all_metrics <- function(data, observed, predicted) {
  summarise(data,
    n_plots = n(),
    R2 = cor({{observed}}, {{predicted}})^2,
    RMSE = rmse({{observed}}, {{predicted}}),
    MAE = mae({{observed}}, {{predicted}}),
    MBE = mbe({{observed}}, {{predicted}})
  )
}

# --- Overall Accuracy ---
overall_accuracy_agb <- calculate_all_metrics(validation_data, AGB_observed, AGB_predicted)
overall_accuracy_bgb <- calculate_all_metrics(validation_data, BGB_observed, BGB_predicted)

# --- Stratified Accuracy by Forest Type ---
# **USER: Ensure your column name for Forest Type is correct**
stratified_accuracy_agb <- validation_data %>%
  group_by(Forest_Type) %>%
  calculate_all_metrics(AGB_observed, AGB_predicted)

stratified_accuracy_bgb <- validation_data %>%
  group_by(Forest_Type) %>%
  calculate_all_metrics(BGB_observed, BGB_predicted)

# Combine into a single summary table
summary_agb <- bind_rows(mutate(overall_accuracy_agb, Forest_Type = "Overall"), stratified_accuracy_agb)
summary_bgb <- bind_rows(mutate(overall_accuracy_bgb, Forest_Type = "Overall"), stratified_accuracy_bgb)

validation_summary <- full_join(summary_agb, summary_bgb, by = "Forest_Type", suffix = c("_AGB", "_BGB"))

# Export the summary table
write_csv(validation_summary, file.path(output_dir_tables, "validation_metrics_summary.csv"))
cat("Validation summary table saved.\n")

#----------------------------------------------------------------------------------
# 5. GENERATE AND EXPORT VISUALIZATIONS
#----------------------------------------------------------------------------------

cat("Generating and exporting validation plots...\n")

# Define a function for creating scatter plots
create_scatter_plot <- function(data, observed, predicted, title) {
  ggplot(data, aes(x = {{observed}}, y = {{predicted}})) +
    geom_point(alpha = 0.6, color = "#006837") +
    geom_abline(intercept = 0, slope = 1, linetype = "dashed", color = "red", size = 1) + # 1:1 line
    geom_smooth(method = "lm", se = FALSE, color = "black") + # Regression line
    stat_cor(aes(label = paste(..rr.label.., ..p.label.., sep = "~`,`~")), label.x.npc = 0.05, label.y.npc = 0.9) +
    labs(
      title = title,
      subtitle = "Model Predicted vs. Field Observed Biomass",
      x = "Observed Biomass (t/ha)",
      y = "Predicted Biomass (t/ha)"
    ) +
    theme_bw() +
    coord_fixed(ratio = 1, xlim = range(c(data[[deparse(substitute(observed))]], data[[deparse(substitute(predicted))]])), ylim = range(c(data[[deparse(substitute(observed))]], data[[deparse(substitute(predicted))]])))