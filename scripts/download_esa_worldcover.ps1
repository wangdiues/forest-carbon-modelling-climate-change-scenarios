# scripts/download_esa_worldcover.ps1
# Download ESA WorldCover 2021 tiles for Bhutan (10m Resolution)

$tiles = @(
    "N24E087",
    "N24E090",
    "N27E087",
    "N27E090"
)

$base_url = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_"
$output_dir = "data/rasters/LandCover/ESA_WorldCover_2021"

if (-not (Test-Path $output_dir)) {
    New-Item -ItemType Directory -Path $output_dir -Force | Out-Null
}

foreach ($tile in $tiles) {
    $url = "$base_url$tile_Map.tif"
    $output_file = Join-Path $output_dir "$tile_ESA_WorldCover_2021.tif"
    
    if (-not (Test-Path $output_file)) {
        Write-Host "Downloading tile $tile from $url..."
        Invoke-WebRequest -Uri $url -OutFile $output_file
    } else {
        Write-Host "Tile $tile already exists, skipping."
    }
}

Write-Host "ESA WorldCover 2021 tiles downloaded to $output_dir"