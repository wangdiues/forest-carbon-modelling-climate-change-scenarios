import requests
import xarray as xr
import numpy as np
from urllib.parse import urljoin

# ESA CCI Biomass THREDDS server
base_url = "https://data.cci.ceda.ac.uk/thredds/dodsC/esacci/biomass/data/agb/maps/v4.0/netcdf/"

# Available years and filenames
files = {
    2010: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2010-fv4.0.nc",
    2017: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2017-fv4.0.nc", 
    2018: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2018-fv4.0.nc",
    2019: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2019-fv4.0.nc",
    2020: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2020-fv4.0.nc"
}

# Bhutan bounding box (approximate)
bhutan_bbox = {
    'lat_min': 26.7,
    'lat_max': 28.3, 
    'lon_min': 88.8,
    'lon_max': 92.1
}

def download_biomass_data(year, output_path=None):
    """
    Download ESA CCI Biomass data for a specific year
    """
    if year not in files:
        print(f"Data not available for year {year}")
        print(f"Available years: {list(files.keys())}")
        return None
    
    url = urljoin(base_url, files[year])
    print(f"Downloading {year} biomass data from: {url}")
    
    try:
        # Open dataset directly from THREDDS
        ds = xr.open_dataset(url)
        print(f"Dataset loaded successfully!")
        print(f"Variables: {list(ds.variables.keys())}")
        print(f"Dimensions: {ds.dims}")
        
        # Subset to Bhutan region
        ds_bhutan = ds.sel(
            lat=slice(bhutan_bbox['lat_min'], bhutan_bbox['lat_max']),
            lon=slice(bhutan_bbox['lon_min'], bhutan_bbox['lon_max'])
        )
        
        print(f"Bhutan subset shape: {ds_bhutan.dims}")
        
        if output_path:
            ds_bhutan.to_netcdf(output_path)
            print(f"Saved to: {output_path}")
        
        return ds_bhutan
        
    except Exception as e:
        print(f"Error downloading data: {e}")
        return None

def convert_to_geotiff(ds, variable_name, output_path):
    """
    Convert NetCDF to GeoTIFF for use in GEE
    """
    try:
        import rioxarray as rxr
        
        # Select the biomass variable
        data = ds[variable_name]
        
        # Set spatial dimensions
        data.rio.set_spatial_dims(x_dim="lon", y_dim="lat", inplace=True)
        data.rio.write_crs("epsg:4326", inplace=True)
        
        # Save as GeoTIFF
        data.rio.to_raster(output_path)
        print(f"GeoTIFF saved: {output_path}")
        
    except ImportError:
        print("rioxarray not installed. Install with: pip install rioxarray")
    except Exception as e:
        print(f"Error converting to GeoTIFF: {e}")

# Example usage
if __name__ == "__main__":
    # Download 2020 data (closest to your needs)
    ds_2020 = download_biomass_data(2020, "bhutan_biomass_2020.nc")
    
    if ds_2020:
        # Check available variables
        print("\nAvailable variables:")
        for var in ds_2020.variables:
            if len(ds_2020[var].dims) >= 2:  # Spatial variables
                print(f"  {var}: {ds_2020[var].long_name if 'long_name' in ds_2020[var].attrs else 'No description'}")
        
        # Convert to GeoTIFF (requires rioxarray)
        # convert_to_geotiff(ds_2020, 'agb', 'bhutan_agb_2020.tif')
    
    # For 2014, use 2010 data as proxy or interpolate
    print("\nNote: 2014 data not directly available.")
    print("Options:")
    print("1. Use 2010 data as baseline")
    print("2. Interpolate between 2010 and 2017")
    print("3. Use forest change data to estimate 2014 values")