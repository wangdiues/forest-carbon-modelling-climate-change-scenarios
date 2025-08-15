
# MASTER PROMPT: Forest Carbon Modeling for Bhutan (GEE + R)
# SECTION: 3.8 Time-Series Net Primary Productivity (NPP) Trend Analysis
# R Script: Mann-Kendall and Theil-Sen Trend Analysis of NPP
# Author: Gemini
# Date: 2025-07-22

#----------------------------------------------------------------------------------
# 1. SETUP & LIBRARY LOADING
#----------------------------------------------------------------------------------

# Install necessary packages
packages <- c("terra", "trend", "ggplot2", "dplyr", "readr", "tmap")
new_packages <- packages[!(packages %in% installed.packages()["Package"])]
if(length(new_packages)) install.packages(new_packages)

# Load libraries
lapply(packages, library, character.only = TRUE)

#----------------------------------------------------------------------------------
# 2. DEFINE FILE PATHS AND DIRECTORIES
#----------------------------------------------------------------------------------

# Base directory
base_dir <- "/mnt/f/Forest_Carbon_Sequestration"

# Input directory (where GEE exports are saved)
# **USER: Make sure your exported NPP files are here.**
data_dir_npp <- file.path(base_dir, "data", "rasters", "NPP_2014-2024")

# Output directories
output_dir_rasters <- file.path(base_dir, "outputs", "rasters", "NPP_trends")
output_dir_maps <- file.path(base_dir, "outputs", "maps")
output_dir_figures <- file.path(base_dir, "outputs", "figures")

# Create output directories
dir.create(output_dir_rasters, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_maps, showWarnings = FALSE, recursive = TRUE)
dir.create(output_dir_figures, showWarnings = FALSE, recursive = TRUE)

#----------------------------------------------------------------------------------
# 3. LOAD NPP DATA
#----------------------------------------------------------------------------------

cat("Loading annual NPP rasters...\n")

# List all NPP GeoTIFF files from the input directory
npp_files <- list.files(path = data_dir_npp, pattern = "^NPP_Bhutan_\\d{4}\\.tif$", full.names = TRUE)

if (length(npp_files) == 0) {
  stop("No NPP files found in:", data_dir_npp, ". Please check the path and filenames.")
}

# Load the files as a multi-layer SpatRaster
npp_stack <- rast(npp_files)

# Set the time dimension for the raster stack
years <- 2014:2024
time(npp_stack) <- as.Date(paste0(years, "-01-01"))

#----------------------------------------------------------------------------------
# 4. PERFORM PIXEL-WISE TREND ANALYSIS
#----------------------------------------------------------------------------------

cat("Performing pixel-wise Mann-Kendall and Theil-Sen analysis... (This may take a while)\n")

# Define a function to apply to each pixel
# The function takes a vector of NPP values for a single pixel
calculate_trends <- function(pixel_values) {
  # Ensure there are enough data points to run the test
  if (sum(!is.na(pixel_values)) < 4) {
    return(c(NA, NA, NA)) # Return NA for slope, intercept, and p-value
  }
  
  # Perform the Theil-Sen analysis
  ts_result <- sens.slope(pixel_values, level = 0.95)
  
  # Extract results
  p_value <- ts_result$p.value
  slope <- ts_result$estimates["Sen's slope"]
  intercept <- ts_result$estimates["Intercept"]
  
  return(c(slope, intercept, p_value))
}

# Use terra::app to apply the function to each pixel in the stack
# The output will be a 3-layer raster: [slope, intercept, p-value]
trend_results_raster <- app(npp_stack, fun = calculate_trends, cores = parallel::detectCores() - 1)

names(trend_results_raster) <- c("Theil_Sen_Slope", "Intercept", "P_Value")

#----------------------------------------------------------------------------------
# 5. PROCESS AND EXPORT RESULTS
#----------------------------------------------------------------------------------

cat("Processing and exporting trend analysis results...\n")

# Extract the individual result layers
theil_sen_slope <- trend_results_raster[[1]]
p_value <- trend_results_raster[[3]]

# Create a raster of significant trends (where p < 0.05)
significant_slope <- ifel(p_value < 0.05, theil_sen_slope, NA)
names(significant_slope) <- "Significant_NPP_Trend"

# Export the rasters
writeRaster(theil_sen_slope, file.path(output_dir_rasters, "NPP_Theil_Sen_Slope_2014-2024.tif"), overwrite = TRUE)
writeRaster(p_value, file.path(output_dir_rasters, "NPP_Mann_Kendall_P_Value_2014-2024.tif"), overwrite = TRUE)
writeRaster(significant_slope, file.path(output_dir_rasters, "NPP_Significant_Trend_p005_2014-2024.tif"), overwrite = TRUE)

#----------------------------------------------------------------------------------
# 6. VISUALIZE AND MAP RESULTS
#----------------------------------------------------------------------------------

cat("Generating and saving trend maps...\n")

# Map of the Theil-Sen Slope (NPP trend)
# Use a diverging palette to show positive (greening) and negative (browning) trends
trend_palette <- RColorBrewer::brewer.pal(11, "BrBG")
map_slope <- tm_shape(theil_sen_slope) +
  tm_raster(title = "NPP Trend\n(gC/m²/yr²)", palette = trend_palette, style = "cont", midpoint = 0) +
  tm_layout(main.title = "NPP Trend (Theil-Sen Slope) 2014-2024", legend.outside = TRUE) +
  tm_grid(lines = FALSE) + tm_compass(type = "arrow") + tm_scale_bar()

tmap_save(map_slope, file.path(output_dir_maps, "NPP_Trend_Slope_Map.png"), width=8, height=6, dpi=500)

# Map of only the statistically significant trends
map_sig_slope <- tm_shape(significant_slope) +
  tm_raster(title = "Significant NPP Trend\n(gC/m²/yr²)", palette = trend_palette, style = "cont", midpoint = 0) +
  tm_layout(main.title = "Significant NPP Trends (p < 0.05) 2014-2024", legend.outside = TRUE) +
  tm_grid(lines = FALSE) + tm_compass(type = "arrow") + tm_scale_bar()

tmap_save(map_sig_slope, file.path(output_dir_maps, "NPP_Significant_Trend_Map.png"), width=8, height=6, dpi=500)

# --- Create a summary plot of national average NPP over time ---
cat("Generating national average NPP trend plot...\n")
national_avg_npp <- global(npp_stack, "mean", na.rm = TRUE)
national_avg_npp$year <- years

npp_trend_plot <- ggplot(national_avg_npp, aes(x = year, y = mean)) +
  geom_line(color = "darkgreen", size = 1) +
  geom_point(color = "darkgreen", size = 2) +
  geom_smooth(method = "lm", se = FALSE, color = "black", linetype = "dashed") +
  labs(
    title = "Average Annual NPP Across Bhutan (2014-2024)",
    x = "Year",
    y = "Mean NPP (g C / m² / year)"
  ) +
  theme_minimal()

ggsave(
  file.path(output_dir_figures, "National_Average_NPP_Trend.png"),
  plot = npp_trend_plot,
  width = 8, height = 5, dpi = 500
)

cat("--- Script Finished ---\n")
