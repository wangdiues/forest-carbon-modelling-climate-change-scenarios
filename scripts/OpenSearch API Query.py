import requests
import xml.etree.ElementTree as ET
from urllib.parse import urlencode
import json

def search_cci_biomass_data(bbox=None, start_date=None, end_date=None):
    """
    Search for ESA CCI Biomass data using OpenSearch API
    """
    base_url = "https://archive.opensearch.ceda.ac.uk/opensearch/request"
    
    # Default parameters for biomass data
    params = {
        'httpAccept': 'application/atom+xml',
        'parentIdentifier': 'esacci-biomass',
        'maximumRecords': 50,
        'startRecord': 1
    }
    
    # Add spatial filter for Bhutan
    if bbox:
        params['bbox'] = f"{bbox['lon_min']},{bbox['lat_min']},{bbox['lon_max']},{bbox['lat_max']}"
    
    # Add temporal filter
    if start_date and end_date:
        params['startDate'] = start_date
        params['endDate'] = end_date
    
    try:
        response = requests.get(base_url, params=params)
        response.raise_for_status()
        
        # Parse XML response
        root = ET.fromstring(response.content)
        
        # Extract entries
        entries = []
        for entry in root.findall('.//{http://www.w3.org/2005/Atom}entry'):
            title = entry.find('.//{http://www.w3.org/2005/Atom}title')
            summary = entry.find('.//{http://www.w3.org/2005/Atom}summary')
            
            # Find download links
            links = []
            for link in entry.findall('.//{http://www.w3.org/2005/Atom}link'):
                href = link.get('href')
                rel = link.get('rel')
                if href and 'data.cci.ceda.ac.uk' in href:
                    links.append({'href': href, 'rel': rel})
            
            entries.append({
                'title': title.text if title is not None else 'No title',
                'summary': summary.text if summary is not None else 'No summary',
                'links': links
            })
        
        return entries
        
    except Exception as e:
        print(f"Error searching data: {e}")
        return []

def get_biomass_direct_urls():
    """
    Get direct URLs for ESA CCI Biomass data
    """
    base_url = "https://data.cci.ceda.ac.uk/esacci/biomass/data/agb/maps/v4.0/netcdf/"
    
    # Available files
    files = {
        2010: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2010-fv4.0.nc",
        2017: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2017-fv4.0.nc",
        2018: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2018-fv4.0.nc", 
        2019: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2019-fv4.0.nc",
        2020: "ESACCI-BIOMASS-L4-AGB-MERGED-100m-2020-fv4.0.nc"
    }
    
    urls = {}
    for year, filename in files.items():
        urls[year] = {
            'direct_download': base_url + filename,
            'thredds_opendap': f"https://data.cci.ceda.ac.uk/thredds/dodsC/esacci/biomass/data/agb/maps/v4.0/netcdf/{filename}",
            'thredds_wms': f"https://data.cci.ceda.ac.uk/thredds/wms/esacci/biomass/data/agb/maps/v4.0/netcdf/{filename}",
            'size_estimate': "~1.5GB (global 100m resolution)"
        }
    
    return urls

# Example usage
if __name__ == "__main__":
    # Search for biomass data
    bhutan_bbox = {
        'lat_min': 26.7, 'lat_max': 28.3,
        'lon_min': 88.8, 'lon_max': 92.1
    }
    
    print("Searching for ESA CCI Biomass data...")
    results = search_cci_biomass_data(
        bbox=bhutan_bbox,
        start_date='2010-01-01',
        end_date='2020-12-31'
    )
    
    print(f"\nFound {len(results)} datasets")
    for i, result in enumerate(results[:5]):  # Show first 5
        print(f"\n{i+1}. {result['title']}")
        print(f"   Summary: {result['summary'][:100]}...")
        for link in result['links'][:2]:  # Show first 2 links
            print(f"   Link: {link['href']}")
    
    print("\n" + "="*50)
    print("DIRECT ACCESS URLS:")
    urls = get_biomass_direct_urls()
    
    for year, info in urls.items():
        print(f"\n{year} Biomass Data:")
        print(f"  Direct Download: {info['direct_download']}")
        print(f"  THREDDS OPeNDAP: {info['thredds_opendap']}")
        print(f"  Size: {info['size_estimate']}")