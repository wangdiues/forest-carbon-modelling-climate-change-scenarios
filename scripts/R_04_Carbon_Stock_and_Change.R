

# MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)
# SECTION: 3.7 Carbon Stock Estimation and Change Detection
# R Script: Carbon and CO2 Calculation and Trend Analysis
# Author: Gemini
# Date: 2025-07-22

#----------------------------------------------------------------------------------
# 1. SETUP & LIBRARY LOADING
#----------------------------------------------------------------------------------

# Install necessary packages
packages <- c("terra", "sf", "dplyr", "readr", "tmap")
new_packages <- packages[!(packages %in% installed.packages()["Package"])]
if(length(new_packages)) install.packages(new_packages)

# Load libraries
lapply(packages, library, character.only = TRUE)

#----------------------------------------------------------------------------------
# 2. DEFINE CONSTANTS AND FILE PATHS
#----------------------------------------------------------------------------------

# Constants
CARBON_FRACTION <- 0.47
CO2_CONVERSION_FACTOR <- 3.67
TIME_PERIOD_YEARS <- 10 # 2024 - 2014

# Base directory
base_dir <- "/mnt/f/Forest_Carbon_Sequestration"

# Input directories
data_dir_rasters <- file.path(base_dir, "data", "rasters")
data_dir_shapefiles <- file.path(base_dir, "data", "shapefiles")
outputs_dir_rasters <- file.path(base_dir, "outputs", "rasters")

# Output directories
output_dir_final_rasters <- file.path(base_dir, "outputs", "rasters", "final_carbon_products")
output_dir_tables <- file.path(base_dir, "outputs", "tables")
output_dir_maps <- file.path(base_dir, "outputs", "maps")

# Create output directories
dir.create(output_dir_final_rasters, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_tables, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_maps, showWarnings = FALSE, recursive = TRUE)

# --- INPUT FILE PATHS --- (USER: VERIFY FILENAMES)
# Biomass Rasters
agb_2014_path <- file.path(data_dir_rasters, "AGB_2014_500m.tif")
bgb_2014_path <- file.path(outputs_dir_rasters, "BGB_2014_500m.tif")
agb_2020_path <- file.path(data_dir_rasters, "AGB_2020_500m.tif")
bgb_2020_path <- file.path(outputs_dir_rasters, "BGB_2020_500m.tif")

# Use the high-quality ensemble AGB for 2024 if it exists
agb_2024_ensemble_path <- file.path(outputs_dir_rasters, "AGB_Ensemble_100m.tif")
agb_2024_projected_path <- file.path(outputs_dir_rasters, "AGB_2024_projected_500m.tif")

# LCMP Shapefile for recalculating BGB 2024
lcmp_path <- file.path(data_dir_shapefiles, "LCMP_2016.shp")

#----------------------------------------------------------------------------------
# 3. LOAD AND PREPARE DATA
#----------------------------------------------------------------------------------

cat("Loading biomass rasters...\n")
agb_2014 <- rast(agb_2014_path)
bgb_2014 <- rast(bgb_2014_path)
agb_2020 <- rast(agb_2020_path)
bgb_2020 <- rast(bgb_2020_path)

# Load the best available 2024 AGB
if (file.exists(agb_2024_ensemble_path)) {
  cat("Using high-resolution Ensemble AGB for 2024.\n")
  agb_2024 <- rast(agb_2024_ensemble_path)
} else {
  cat("Ensemble AGB not found. Using projected AGB for 2024.\n")
  agb_2024 <- rast(agb_2024_projected_path)
}

# --- Recalculate BGB 2024 for consistency with the AGB map ---
cat("Recalculating BGB 2024 based on the final AGB raster...\n")
lcmp <- st_read(lcmp_path)
attribute_column <- "CLASS_NAME" # USER: Verify this column name
rs_ratios <- data.frame(
  forest_type = c("Subtropical Broadleaf Forests", "Warm Broadleaf Forests", "Mixed Conifer Forests", "Fir and Cool Broadleaf Forests"),
  ratio = c(0.24, 0.20, 0.22, 0.25)
)
lcmp_with_ratios <- lcmp %>% left_join(rs_ratios, by = setNames("forest_type", attribute_column)) %>% mutate(ratio = ifelse(is.na(ratio), 0, ratio))

# Rasterize R:S ratios to the grid of the final 2024 AGB map
rs_raster <- rasterize(vect(lcmp_with_ratios), agb_2024, field = "ratio")
bgb_2024 <- agb_2024 * rs_raster

# --- Align all rasters to the final 2024 grid (100m or 500m) ---
cat("Aligning all rasters to a consistent grid...\n")
agb_2014_aligned <- resample(agb_2014, agb_2024, method = "bilinear")
bgb_2014_aligned <- resample(bgb_2014, agb_2024, method = "bilinear")
agb_2020_aligned <- resample(agb_2020, agb_2024, method = "bilinear")
bgb_2020_aligned <- resample(bgb_2020, agb_2024, method = "bilinear")

#----------------------------------------------------------------------------------
# 4. CALCULATE CARBON AND CO2 STOCKS
#----------------------------------------------------------------------------------

cat("Calculating Carbon and CO2 stocks for each year...\n")

# Function to calculate carbon and CO2
calculate_carbon <- function(agb, bgb) {
  total_biomass <- agb + bgb
  carbon_stock <- total_biomass * CARBON_FRACTION
  co2_equivalent <- carbon_stock * CO2_CONVERSION_FACTOR
  return(c(carbon_stock, co2_equivalent))
}

# Calculate for each year
carbon_2014_stack <- calculate_carbon(agb_2014_aligned, bgb_2014_aligned)
names(carbon_2014_stack) <- c("Carbon_2014_tC_ha", "CO2eq_2014_tCO2_ha")

carbon_2020_stack <- calculate_carbon(agb_2020_aligned, bgb_2020_aligned)
names(carbon_2020_stack) <- c("Carbon_2020_tC_ha", "CO2eq_2020_tCO2_ha")

carbon_2024_stack <- calculate_carbon(agb_2024, bgb_2024)
names(carbon_2024_stack) <- c("Carbon_2024_tC_ha", "CO2eq_2024_tCO2_ha")

#----------------------------------------------------------------------------------
# 5. CALCULATE CARBON SEQUESTRATION RATE
#----------------------------------------------------------------------------------

cat("Calculating carbon sequestration rate (2014-2024)...\n")

# Total change over the period
carbon_change <- carbon_2024_stack[[1]] - carbon_2014_stack[[1]]
co2_change <- carbon_2024_stack[[2]] - carbon_2014_stack[[2]]

# Annualized rate
annual_carbon_seq_rate <- carbon_change / TIME_PERIOD_YEARS
annual_co2_seq_rate <- co2_change / TIME_PERIOD_YEARS

names(annual_carbon_seq_rate) <- "Annual_Carbon_Sequestration_Rate_tC_ha_yr"
names(annual_co2_seq_rate) <- "Annual_CO2_Sequestration_Rate_tCO2_ha_yr"

#----------------------------------------------------------------------------------
# 6. EXPORT RASTERS AND TABLES
#----------------------------------------------------------------------------------

cat("Exporting final carbon rasters...\n")

# Export carbon stock rasters
writeRaster(carbon_2014_stack, file.path(output_dir_final_rasters, "Carbon_CO2_2014.tif"), overwrite = TRUE)
writeRaster(carbon_2020_stack, file.path(output_dir_final_rasters, "Carbon_CO2_2020.tif"), overwrite = TRUE)
writeRaster(carbon_2024_stack, file.path(output_dir_final_rasters, "Carbon_CO2_2024.tif"), overwrite = TRUE)

# Export sequestration rate rasters
writeRaster(annual_carbon_seq_rate, file.path(output_dir_final_rasters, "Annual_Carbon_Sequestration_Rate.tif"), overwrite = TRUE)
writeRaster(annual_co2_seq_rate, file.path(output_dir_final_rasters, "Annual_CO2_Sequestration_Rate.tif"), overwrite = TRUE)

# --- Calculate and Export National Summary Table ---
cat("Calculating and exporting national summary statistics...\n")

# Get pixel area in hectares
pixel_area_ha <- prod(res(agb_2024)) / 10000

# Function to calculate national total in Megatonnes (Mt)
calculate_national_total_Mt <- function(raster) {
  total_tonnes <- global(raster, "sum", na.rm = TRUE)$sum * pixel_area_ha
  total_megatonnes <- total_tonnes / 1e6
  return(total_megatonnes)
}

summary_table <- data.frame(
  Year = c(2014, 2020, 2024),
  Total_Carbon_Stock_MtC = c(
    calculate_national_total_Mt(carbon_2014_stack[[1]]),
    calculate_national_total_Mt(carbon_2020_stack[[1]]),
    calculate_national_total_Mt(carbon_2024_stack[[1]])
  ),
  Total_CO2_Equivalent_MtCO2 = c(
    calculate_national_total_Mt(carbon_2014_stack[[2]]),
    calculate_national_total_Mt(carbon_2020_stack[[2]]),
    calculate_national_total_Mt(carbon_2024_stack[[2]])
  )
)

write_csv(summary_table, file.path(output_dir_tables, "national_carbon_stock_summary.csv"))

#----------------------------------------------------------------------------------
# 7. VISUALIZE AND MAP RESULTS
#----------------------------------------------------------------------------------

cat("Generating and saving final maps...\n")

# Map of 2024 Carbon Stock
map_carbon_2024 <- tm_shape(carbon_2024_stack[[1]]) +
  tm_raster(title = "Carbon Stock 2024\n(tC/ha)", palette = "Greens", style = "cont") +
  tm_layout(main.title = "Total Carbon Stock in 2024", legend.outside = TRUE) +
  tm_grid(lines = FALSE) + tm_compass(type = "arrow") + tm_scale_bar()

tmap_save(map_carbon_2024, file.path(output_dir_maps, "Carbon_Stock_2024_Map.png"), width=8, height=6, dpi=500)

# Map of Annual Carbon Sequestration Rate
# Use a diverging palette to show gains and losses
seq_palette <- RColorBrewer::brewer.pal(11, "RdYlGn")
map_seq_rate <- tm_shape(annual_carbon_seq_rate) +
  tm_raster(title = "Annual Carbon Sequestration\n(tC/ha/yr)", palette = seq_palette, style = "cont") +
  tm_layout(main.title = "Annual Carbon Sequestration Rate (2014-2024)", legend.outside = TRUE) +
  tm_grid(lines = FALSE) + tm_compass(type = "arrow") + tm_scale_bar()

tmap_save(map_seq_rate, file.path(output_dir_maps, "Annual_Carbon_Sequestration_Rate_Map.png"), width=8, height=6, dpi=500)

cat("--- Script Finished ---\n")

