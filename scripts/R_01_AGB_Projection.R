

# MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)
# SECTION: 3.4 Aboveground Biomass (AGB) Estimation
# R Script: AGB Modeling and Projection
# Author: Gemini
# Date: 2025-07-22

#----------------------------------------------------------------------------------
# 1. SETUP & LIBRARY LOADING
#----------------------------------------------------------------------------------

# Install packages if they are not already installed
if (!requireNamespace("terra", quietly = TRUE)) install.packages("terra")
if (!requireNamespace("ggplot2", quietly = TRUE)) install.packages("ggplot2")
if (!requireNamespace("dplyr", quietly = TRUE)) install.packages("dplyr")
if (!requireNamespace("readr", quietly = TRUE)) install.packages("readr")
if (!requireNamespace("tmap", quietly = TRUE)) install.packages("tmap")

# Load required libraries
library(terra)
library(ggplot2)
library(dplyr)
library(readr)
library(tmap)

#----------------------------------------------------------------------------------
# 2. DEFINE FILE PATHS AND DIRECTORIES
#----------------------------------------------------------------------------------

# Set the base directory
base_dir <- "/mnt/f/Forest_Carbon_Sequestration"

# Define input and output directories based on the project structure
data_dir <- file.path(base_dir, "data", "rasters")
output_dir_maps <- file.path(base_dir, "outputs", "maps")
output_dir_rasters <- file.path(base_dir, "outputs", "rasters")
output_dir_tables <- file.path(base_dir, "outputs", "tables")

# Create output directories if they don't exist
dir.create(output_dir_maps, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_rasters, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_tables, showWarnings = FALSE, recursive = TRUE)

# Define file paths for the input rasters (exported from GEE)
agb_2014_path <- file.path(data_dir, "AGB_2014_500m.tif")
agb_2020_path <- file.path(data_dir, "AGB_2020_500m.tif")
evi_2014_path <- file.path(data_dir, "EVI_mean_2014_500m.tif")
evi_2020_path <- file.path(data_dir, "EVI_mean_2020_500m.tif")
evi_slope_path <- file.path(data_dir, "EVI_slope_2014_2020_500m.tif")

#----------------------------------------------------------------------------------
# 3. LOAD AND PRE-PROCESS RASTERS
#----------------------------------------------------------------------------------

# Load the rasters using terra
cat("Loading rasters...\n")
agb_2014 <- rast(agb_2014_path)
agb_2020 <- rast(agb_2020_path)
evi_2014 <- rast(evi_2014_path)
evi_2020 <- rast(evi_2020_path)
evi_slope <- rast(evi_slope_path)

# Stack the AGB and EVI rasters for regression analysis
# Ensure they have the same extent and resolution (already handled in GEE)
regression_stack <- c(agb_2014, agb_2020, evi_2014, evi_2020)
names(regression_stack) <- c("agb_2014", "agb_2020", "evi_2014", "evi_2020")

# Convert stack to a data frame for regression, removing NA values
# This can be memory intensive for large areas. A sample could be used instead.
cat("Preparing data for regression...\n")
df <- as.data.frame(regression_stack, xy = TRUE, na.rm = TRUE)

#----------------------------------------------------------------------------------
# 4. DERIVE CALIBRATION COEFFICIENT (α)
#----------------------------------------------------------------------------------

# We need to relate the CHANGE in AGB to the CHANGE in EVI.
# Create columns for the differences.
df$agb_diff <- df$agb_2020 - df$agb_2014
df$evi_diff <- df$evi_2020 - df$evi_2014

# Run a linear model to find the relationship (alpha)
# We force the intercept through zero, assuming no change in AGB if EVI is stable.
# lm(Y ~ X + 0) or lm(Y ~ X - 1) forces the intercept to zero.
cal_model <- lm(agb_diff ~ evi_diff + 0, data = df)
alpha <- coef(cal_model)["evi_diff"]

# Print the summary of the model and the derived alpha
cat("--- Regression Model Summary ---\n")
print(summary(cal_model))
cat("\nDerived Calibration Coefficient (α):", alpha, "\n\n")

#----------------------------------------------------------------------------------
# 5. PROJECT AGB FOR 2024
#----------------------------------------------------------------------------------

# The time difference between 2020 and 2024 is 4 years.
# The evi_slope is the annual change, so we multiply by 4.
# AGB_2024 = AGB_2020 + (Annual_EVI_Change * 4 years * alpha)

cat("Projecting AGB for 2024...\n")
agb_2024 <- agb_2020 + (evi_slope * 4 * alpha)

# Set negative AGB predictions to 0, as biomass cannot be negative.
agb_2024[agb_2024 < 0] <- 0
names(agb_2024) <- "AGB_2024_projected"

#----------------------------------------------------------------------------------
# 6. EXPORT RESULTS
#----------------------------------------------------------------------------------

# --- EXPORT RASTERS ---
cat("Exporting projected AGB raster...\n")
writeRaster(
  agb_2024, 
  file.path(output_dir_rasters, "AGB_2024_projected_500m.tif"),
  overwrite = TRUE,
  gdal=c("COMPRESS=LZW")
)

# --- EXPORT TABLES ---
# Save the regression summary to a text file
model_summary_text <- capture.output(summary(cal_model))
writeLines(model_summary_text, file.path(output_dir_tables, "agb_evi_regression_summary.txt"))

# Save alpha value
write.csv(data.frame(alpha = alpha), file.path(output_dir_tables, "alpha_coefficient.csv"), row.names = FALSE)

cat("Outputs saved to the 'outputs' directory.\n")

#----------------------------------------------------------------------------------
# 7. VISUALIZE AND MAP RESULTS
#----------------------------------------------------------------------------------

cat("Generating and saving AGB maps...\n")

# Define a consistent color palette for AGB maps
agb_palette <- viridis::viridis(100, option = "D")

# Create a map for AGB 2024
map_2024 <- tm_shape(agb_2024) +
  tm_raster(title = "AGB 2024 (t/ha)", palette = agb_palette, style = "cont") +
  tm_layout(
    main.title = "Projected Aboveground Biomass (AGB) for 2024 in Bhutan",
    legend.outside = TRUE,
    legend.title.size = 1.2,
    legend.text.size = 0.9
  ) +
  tm_grid(lines = FALSE) +
  tm_compass(type = "arrow", position = c("right", "top")) +
  tm_scale_bar(position = c("left", "bottom"))

# Save the map as a PNG file
tmap_save(
  map_2024, 
  filename = file.path(output_dir_maps, "AGB_2024_Projected_Map.png"),
  width = 297, 
  height = 210, 
  units = "mm", 
  dpi = 500
)

cat("--- Script Finished ---\n")

