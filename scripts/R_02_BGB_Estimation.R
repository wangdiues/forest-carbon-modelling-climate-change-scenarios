# MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)
# SECTION: 3.5 Belowground Biomass (BGB) Estimation
# R Script: BGB Calculation from AGB and Forest Types
# Author: Gemini
# Date: 2025-07-22

#----------------------------------------------------------------------------------
# 1. SETUP & LIBRARY LOADING
#----------------------------------------------------------------------------------

# Install packages if they are not already installed
if (!requireNamespace("terra", quietly = TRUE)) install.packages("terra")
if (!requireNamespace("sf", quietly = TRUE)) install.packages("sf")
if (!requireNamespace("dplyr", quietly = TRUE)) install.packages("dplyr")
if (!requireNamespace("tmap", quietly = TRUE)) install.packages("tmap")

# Load required libraries
library(terra)
library(sf)
library(dplyr)
library(tmap)

#----------------------------------------------------------------------------------
# 2. DEFINE FILE PATHS AND DIRECTORIES
#----------------------------------------------------------------------------------

# Set the base directory
base_dir <- "/mnt/f/Forest_Carbon_Sequestration"

# Define input and output directories
data_dir_rasters <- file.path(base_dir, "data", "rasters")
data_dir_shapefiles <- file.path(base_dir, "data", "shapefiles")
output_dir_rasters <- file.path(base_dir, "outputs", "rasters")
output_dir_maps <- file.path(base_dir, "outputs", "maps")

# Create output directories if they don't exist
dir.create(output_dir_rasters, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_maps, showWarnings = FALSE, recursive = TRUE)

# --- INPUT FILE PATHS ---
# AGB Rasters (from previous step and GEE)
agb_2014_path <- file.path(data_dir_rasters, "AGB_2014_500m.tif")
agb_2020_path <- file.path(data_dir_rasters, "AGB_2020_500m.tif")
agb_2024_path <- file.path(output_dir_rasters, "AGB_2024_projected_500m.tif") # Use the projected AGB

# LCMP Shapefile - **USER: PLEASE VERIFY THE FILENAME AND ATTRIBUTE COLUMN**
lcmp_path <- file.path(data_dir_shapefiles, "LCMP_2016.shp") # Assumed filename

#----------------------------------------------------------------------------------
# 3. LOAD DATA
#----------------------------------------------------------------------------------

# Load AGB rasters
cat("Loading AGB rasters...\n")
agb_2014 <- rast(agb_2014_path)
agb_2020 <- rast(agb_2020_path)
agb_2024 <- rast(agb_2024_path)

# Load LCMP 2016 shapefile
cat("Loading LCMP 2016 shapefile...\n")
if (!file.exists(lcmp_path)) {
  stop("ERROR: LCMP shapefile not found at:", lcmp_path, ". Please check the path and filename.")
}
lcmp <- st_read(lcmp_path)

#----------------------------------------------------------------------------------
# 4. CREATE ROOT-TO-SHOOT (R:S) RATIO RASTER
#----------------------------------------------------------------------------------

# IMPORTANT: Identify the correct column in the shapefile that contains forest type names.
# We will assume a column named 'CLASS_NAME'. You may need to change this.
# Use `head(lcmp)` or `names(lcmp)` in your console to inspect the shapefile attributes.
attribute_column <- "CLASS_NAME" # <-- USER: VERIFY THIS COLUMN NAME

if (!attribute_column %in% names(lcmp)) {
  stop("ERROR: The attribute column '", attribute_column, "' was not found in the shapefile. Please inspect the shapefile and update the 'attribute_column' variable.")
}

# Define the root-to-shoot ratios based on the provided forest types
rs_ratios <- data.frame(
  forest_type = c("Subtropical Broadleaf Forests", "Warm Broadleaf Forests", 
                    "Mixed Conifer Forests", "Fir and Cool Broadleaf Forests"),
  ratio = c(0.24, 0.20, 0.22, 0.25)
)

# Create a reclassification matrix from the LCMP data
# This joins the R:S ratio to the shapefile's attribute table
lcmp_with_ratios <- lcmp %>%
  left_join(rs_ratios, by = setNames("forest_type", attribute_column)) %>%
  # Assign a default ratio of 0 for non-forest types to avoid NA values
  mutate(ratio = ifelse(is.na(ratio), 0, ratio))

# Rasterize the shapefile based on the 'ratio' attribute
# The resulting raster will have the R:S ratio as its pixel value.
# It will be aligned to the AGB raster grid.
cat("Rasterizing forest types to create R:S ratio map...\n")
rs_raster <- rasterize(vect(lcmp_with_ratios), agb_2024, field = "ratio")

#----------------------------------------------------------------------------------
# 5. CALCULATE BELOWGROUND BIOMASS (BGB)
#----------------------------------------------------------------------------------

cat("Calculating BGB for 2014, 2020, and 2024...\n")

# Multiply each AGB raster by the R:S ratio raster
bgb_2014 <- agb_2014 * rs_raster
bgb_2020 <- agb_2020 * rs_raster
bgb_2024 <- agb_2024 * rs_raster

# Set names for the new rasters
names(bgb_2014) <- "BGB_2014"
names(bgb_2020) <- "BGB_2020"
names(bgb_2024) <- "BGB_2024"

#----------------------------------------------------------------------------------
# 6. EXPORT RESULTS
#----------------------------------------------------------------------------------

cat("Exporting BGB rasters...\n")

# Export BGB rasters as GeoTIFFs
writeRaster(bgb_2014, file.path(output_dir_rasters, "BGB_2014_500m.tif"), overwrite = TRUE, gdal=c("COMPRESS=LZW"))
writeRaster(bgb_2020, file.path(output_dir_rasters, "BGB_2020_500m.tif"), overwrite = TRUE, gdal=c("COMPRESS=LZW"))
writeRaster(bgb_2024, file.path(output_dir_rasters, "BGB_2024_500m.tif"), overwrite = TRUE, gdal=c("COMPRESS=LZW"))

#----------------------------------------------------------------------------------
# 7. VISUALIZE AND MAP BGB
#----------------------------------------------------------------------------------

cat("Generating and saving BGB map for 2024...\n")

# Define a color palette for BGB maps (e.g., using a brown-green scale)
bgb_palette <- RColorBrewer::brewer.pal(9, "YlOrBr")

# Create a map for BGB 2024
map_bgb_2024 <- tm_shape(bgb_2024) +
  tm_raster(title = "BGB 2024 (t/ha)", palette = bgb_palette, style = "cont") +
  tm_layout(
    main.title = "Estimated Belowground Biomass (BGB) for 2024 in Bhutan",
    legend.outside = TRUE,
    legend.title.size = 1.2,
    legend.text.size = 0.9
  ) +
  tm_grid(lines = FALSE) +
  tm_compass(type = "arrow", position = c("right", "top")) +
  tm_scale_bar(position = c("left", "bottom"))

# Save the map as a PNG file
tmap_save(
  map_bgb_2024, 
  filename = file.path(output_dir_maps, "BGB_2024_Map.png"),
  width = 297, 
  height = 210, 
  units = "mm", 
  dpi = 500
)

cat("--- Script Finished ---\n")
