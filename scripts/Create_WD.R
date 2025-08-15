# Simple Forest_Carbon_Sequestration Directory Structure Creator
# One-liner approach to create all directories

# Define all directory paths
dirs <- c(
  "F:/Forest_Carbon_Sequestration/data/shapefiles",
  "F:/Forest_Carbon_Sequestration/data/rasters",
  "F:/Forest_Carbon_Sequestration/scripts",
  "F:/Forest_Carbon_Sequestration/outputs/maps",
  "F:/Forest_Carbon_Sequestration/outputs/figures",
  "F:/Forest_Carbon_Sequestration/outputs/tables",
  "F:/Forest_Carbon_Sequestration/outputs/models"
)

# Create all directories at once
sapply(dirs, function(x) dir.create(x, recursive = TRUE, showWarnings = FALSE))

# Create NFI plots CSV placeholder
write.csv(
  data.frame(
    plot_id = character(),
    latitude = numeric(),
    longitude = numeric(),
    AGB = numeric(),
    BGB = numeric()
  ),
  "F:/Forest_Carbon_Sequestration/data/NFI_plots.csv",
  row.names = FALSE
)

cat("Forest_Carbon_Sequestration directory structure created!\n")