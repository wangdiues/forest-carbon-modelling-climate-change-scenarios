"""
NFI Parameter Extractor for Pipeline Configuration

Extracts parameters from NFI reports that can be used to calibrate the pipeline:
- Root-shoot ratios by forest type
- Carbon fraction values
- Forest type classifications
- SOC reference values
- Disturbance rates

Usage:
    python nfi_config_extractor.py --extracted-dir ./extracted --output ./nfi_parameters.yaml
"""

import yaml
import json
import argparse
from pathlib import Path
from datetime import datetime


SCRIPT_DIR = Path(__file__).parent


class NFIParameterExtractor:
    """Extract calibration parameters from NFI report data."""

    def __init__(self, extracted_data_dir):
        self.extracted_dir = Path(extracted_data_dir)
        self.parameters = {
            "metadata": {
                "source": "Bhutan NFI Volume I & II, 2023",
                "extracted_date": datetime.now().strftime("%Y-%m-%d"),
                "notes": "Review and validate before using in pipeline config",
            },
            "carbon_parameters": {
                "carbon_fraction": 0.47,  # IPCC default, check if NFI uses different value
                "root_shoot_ratios": {},
                "carbon_pools_reported": ["AGB", "BGB", "Litter", "Deadwood", "SOC"],
            },
            "forest_types": {
                "classification_system": "NFI Bhutan 2023",
                "types": {},
            },
            "soc_reference": {
                "units": "Tg C",
                "soc_0_30cm": None,
                "soc_0_100cm": None,
                "soc_by_forest_type": {},
            },
            "disturbance_rates": {
                "deforestation_rate_annual_pct": None,
                "degradation_rate_annual_pct": None,
                "fire_affected_area_ha": None,
            },
            "national_statistics": {
                "total_forest_area_ha": None,
                "forest_cover_pct": None,
                "by_dzongkhag": {},
            },
        }

    def load_extracted_tables(self):
        """Load all extracted table data."""
        volume_i_tables = []
        volume_ii_tables = []

        # Load Volume I tables
        vol_i_json = self.extracted_dir / "National-Forest-Inventory-Volume-I_State-of-Forest-Report-2023_tables.json"
        if vol_i_json.exists():
            with open(vol_i_json, "r", encoding="utf-8") as f:
                volume_i_tables = json.load(f)
            print(f"Loaded {len(volume_i_tables)} tables from Volume I")

        # Load Volume II tables
        vol_ii_json = self.extracted_dir / "National-Forest-Inventory-Volume-II_State-of-Forest-Carbon-Report-2023_tables.json"
        if vol_ii_json.exists():
            with open(vol_ii_json, "r", encoding="utf-8") as f:
                volume_ii_tables = json.load(f)
            print(f"Loaded {len(volume_ii_tables)} tables from Volume II")

        return volume_i_tables, volume_ii_tables

    def search_tables_for_patterns(self, tables, keywords, max_results=10):
        """Search tables for rows matching keywords."""
        results = []
        for table in tables:
            for row_idx, row in enumerate(table.get("rows", [])):
                row_text = " ".join(row).lower()
                if any(kw.lower() in row_text for kw in keywords):
                    results.append({
                        "pdf": table.get("pdf"),
                        "page": table.get("page"),
                        "table_index": table.get("table_index"),
                        "row_index": row_idx,
                        "headers": table.get("headers"),
                        "row": row,
                    })
                    if len(results) >= max_results:
                        return results
        return results

    def extract_root_shoot_ratios(self, volume_ii_tables):
        """Attempt to extract root-shoot ratios from Volume II tables."""
        print("\nSearching for root-shoot ratios in Volume II...")

        keywords = ["root", "shoot", "ratio", "belowground", "aboveground", "rsr"]
        matches = self.search_tables_for_patterns(volume_ii_tables, keywords, max_results=20)

        if matches:
            print(f"  Found {len(matches)} potential matches:")
            for m in matches[:5]:
                print(f"    Page {m['page']}, Table {m['table_index']}: {m['row']}")
        else:
            print("  No explicit root-shoot ratios found in tables")
            print("  Note: NFI likely uses IPCC 2006 defaults (check config/scenarios.yaml)")

    def extract_carbon_stock_totals(self, volume_ii_tables):
        """Extract national carbon stock totals from Volume II."""
        print("\nSearching for carbon stock totals in Volume II...")

        keywords = ["total", "carbon", "stock", "national", "summary", "pool"]
        matches = self.search_tables_for_patterns(volume_ii_tables, keywords, max_results=30)

        if matches:
            print(f"  Found {len(matches)} potential carbon stock tables:")
            for m in matches[:10]:
                print(f"\n    Page {m['page']}, Table {m['table_index']}:")
                print(f"    Headers: {m['headers']}")
                print(f"    Row: {m['row']}")
        else:
            print("  No carbon stock totals found in table search")
            print("  Check Volume II full text for narrative reporting")

    def extract_forest_areas(self, volume_i_tables):
        """Extract forest area statistics from Volume I."""
        print("\nSearching for forest area statistics in Volume I...")

        keywords = ["forest", "area", "hectare", "ha", "cover", "total"]
        matches = self.search_tables_for_patterns(volume_i_tables, keywords, max_results=20)

        if matches:
            print(f"  Found {len(matches)} potential area tables:")
            for m in matches[:10]:
                print(f"\n    Page {m['page']}, Table {m['table_index']}:")
                print(f"    Headers: {m['headers']}")
                print(f"    Row: {m['row']}")
        else:
            print("  No forest area statistics found in table search")

    def extract_disturbance_rates(self, volume_i_tables):
        """Extract deforestation/degradation rates from Volume I."""
        print("\nSearching for disturbance rates in Volume I...")

        keywords = ["deforest", "degrad", "loss", "change", "decline", "rate"]
        matches = self.search_tables_for_patterns(volume_i_tables, keywords, max_results=20)

        if matches:
            print(f"  Found {len(matches)} potential disturbance tables:")
            for m in matches[:5]:
                print(f"\n    Page {m['page']}, Table {m['table_index']}:")
                print(f"    Headers: {m['headers']}")
                print(f"    Row: {m['row']}")
        else:
            print("  No explicit disturbance rates found")

    def extract_text_for_values(self, volume_ii_text_path):
        """Search full text for specific numeric values."""
        if not volume_ii_text_path.exists():
            print("WARNING: Volume II full text not found")
            return

        print(f"\nSearching Volume II text for key parameters...")

        with open(volume_ii_text_path, "r", encoding="utf-8") as f:
            text = f.read()

        import re

        # Search for total carbon stock patterns
        patterns = [
            (r"total.*?carbon.*?stock.*?([\d,]+\.?\d*)\s*(?:million|M|Tg|Mt)", "total_carbon_context"),
            (r"carbon.*?(?:million|M|Tg|Mt).*?([\d,]+\.?\d*)", "carbon_million_context"),
            (r"root.*?shoot.*?ratio.*?([\d.]+)", "root_shoot_context"),
            (r"belowground.*?([\d,]+\.?\d*)", "belowground_context"),
        ]

        for pattern, name in patterns:
            matches = re.findall(pattern, text.lower())
            if matches:
                print(f"\n  Pattern '{name}':")
                for m in matches[:5]:
                    print(f"    -> {m}")

    def generate_yaml_config(self, output_path):
        """Generate a YAML configuration file with extracted parameters."""
        # Clean up None values for readability
        def clean_nones(d):
            if isinstance(d, dict):
                return {k: clean_nones(v) for k, v in d.items() if v is not None}
            return d

        clean_params = clean_nones(self.parameters)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write("# Bhutan NFI-Derived Parameters for Pipeline Calibration\n")
            f.write(f"# Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"# Source: National Forest Inventory Volume I & II, 2023\n")
            f.write("#\n")
            f.write("# INSTRUCTIONS:\n")
            f.write("# 1. Review and fill in None values from extracted NFI tables\n")
            f.write("# 2. Compare with current config/scenarios.yaml values\n")
            f.write("# 3. Update pipeline config where NFI values differ\n")
            f.write("# 4. Document rationale for any changes\n")
            f.write("\n")
            yaml.dump(clean_params, f, default_flow_style=False, sort_keys=False, allow_unicode=True)

        print(f"\nGenerated YAML config: {output_path}")
        return output_path

    def generate_manual_review_checklist(self, output_path):
        """Generate a checklist of values to manually extract from PDFs."""
        checklist = {
            "CARBON_STOCK_TOTALS": {
                "description": "National carbon stock totals from Volume II, Chapter 3 or 4",
                "fields": [
                    "Total carbon stock (Tg C)",
                    "AGB carbon (Tg C)",
                    "BGB carbon (Tg C)",
                    "Litter carbon (Tg C)",
                    "Deadwood carbon (Tg C)",
                    "SOC 0-30cm (Tg C)",
                    "SOC 0-100cm (Tg C)",
                ],
            },
            "ROOT_SHOOT_RATIOS": {
                "description": "Root-shoot ratios by forest type from Volume II, Table or Appendix",
                "fields": [
                    "Broadleaved forest RSR",
                    "Conifer forest RSR",
                    "Mixed forest RSR",
                    "Plantation RSR",
                ],
            },
            "FOREST_AREAS": {
                "description": "Forest area by type from Volume I, Chapter 2 or 3",
                "fields": [
                    "Total forest area (ha)",
                    "Broadleaved forest area (ha)",
                    "Conifer forest area (ha)",
                    "Mixed forest area (ha)",
                    "Plantation area (ha)",
                ],
            },
            "DISTURBANCE_RATES": {
                "description": "Deforestation and degradation rates from Volume I",
                "fields": [
                    "Annual deforestation rate (%)",
                    "Annual degradation rate (%)",
                    "Fire-affected area (ha/year)",
                ],
            },
        }

        with open(output_path, "w", encoding="utf-8") as f:
            yaml.dump(checklist, f, default_flow_style=False, sort_keys=False, allow_unicode=True)

        print(f"Generated review checklist: {output_path}")
        return output_path

    def run_extraction(self, output_dir=None):
        """Run full parameter extraction workflow."""
        print("=" * 80)
        print("NFI PARAMETER EXTRACTION")
        print("=" * 80)

        # Load extracted tables
        vol_i_tables, vol_ii_tables = self.load_extracted_tables()

        # Search for key parameters
        self.extract_root_shoot_ratios(vol_ii_tables)
        self.extract_carbon_stock_totals(vol_ii_tables)
        self.extract_forest_areas(vol_i_tables)
        self.extract_disturbance_rates(vol_i_tables)

        # Search full text
        vol_ii_text = self.extracted_dir / "National-Forest-Inventory-Volume-II_State-of-Forest-Carbon-Report-2023_full_text.txt"
        self.extract_text_for_values(vol_ii_text)

        # Generate outputs
        if output_dir is None:
            output_dir = self.extracted_dir
        else:
            output_dir = Path(output_dir)
            output_dir.mkdir(exist_ok=True)

        yaml_path = output_dir / "nfi_parameters.yaml"
        self.generate_yaml_config(yaml_path)

        checklist_path = output_dir / "nfi_manual_review_checklist.yaml"
        self.generate_manual_review_checklist(checklist_path)

        print(f"\n{'='*80}")
        print("EXTRACTION COMPLETE")
        print(f"{'='*80}")
        print(f"Output directory: {output_dir.absolute()}")
        print(f"  - Parameters: nfi_parameters.yaml")
        print(f"  - Review checklist: nfi_manual_review_checklist.yaml")
        print(f"\nNext: Review extracted tables and fill in None values in nfi_parameters.yaml")


def main():
    parser = argparse.ArgumentParser(description="Extract parameters from NFI reports for pipeline calibration")
    parser.add_argument("--extracted-dir", type=str, default="./extracted",
                        help="Directory containing extracted NFI data")
    parser.add_argument("--output", type=str, default=None,
                        help="Output directory for parameter files")
    args = parser.parse_args()

    extractor = NFIParameterExtractor(extracted_data_dir=args.extracted_dir)
    extractor.run_extraction(output_dir=args.output)


if __name__ == "__main__":
    main()
