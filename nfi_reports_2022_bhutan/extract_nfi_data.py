"""
Extract tables and key data from Bhutan NFI reports (Volume I & II).

This script extracts:
- All tables from both PDFs
- Key text content (carbon stock totals, forest area statistics)
- Structured JSON output for downstream use

Usage:
    python extract_nfi_data.py [--output-dir ./extracted]
"""

import json
import os
import sys
import argparse
from pathlib import Path

import pdfplumber


# Paths to NFI reports
SCRIPT_DIR = Path(__file__).parent
VOLUME_I = SCRIPT_DIR / "National-Forest-Inventory-Volume-I_State-of-Forest-Report-2023.pdf"
VOLUME_II = SCRIPT_DIR / "National-Forest-Inventory-Volume-II_State-of-Forest-Carbon-Report-2023.pdf"


def extract_all_tables(pdf_path, output_dir):
    """Extract all tables from a PDF and save as CSV + JSON."""
    pdf_name = pdf_path.stem
    table_data = []

    print(f"\n{'='*80}")
    print(f"Extracting tables from: {pdf_path.name}")
    print(f"{'='*80}")

    with pdfplumber.open(pdf_path) as pdf:
        print(f"  Total pages: {len(pdf.pages)}")

        for page_num, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables()
            if tables:
                print(f"\n  Page {page_num}: found {len(tables)} table(s)")

                for table_idx, table in enumerate(tables):
                    if not table or len(table) < 2:
                        continue

                    # Clean table data
                    cleaned_table = []
                    for row in table:
                        cleaned_row = [str(cell).strip() if cell is not None else "" for cell in row]
                        # Skip completely empty rows
                        if any(cell != "" for cell in cleaned_row):
                            cleaned_table.append(cleaned_row)

                    if not cleaned_table:
                        continue

                    # Determine columns (use first row as header if it looks like one)
                    header = cleaned_table[0]
                    data_rows = cleaned_table[1:]

                    # Normalize column count
                    max_cols = max(len(row) for row in cleaned_table)
                    header = header + [""] * (max_cols - len(header))
                    normalized_rows = []
                    for row in data_rows:
                        normalized_rows.append(row + [""] * (max_cols - len(row)))

                    table_info = {
                        "pdf": pdf_name,
                        "page": page_num,
                        "table_index": table_idx,
                        "headers": header,
                        "rows": normalized_rows,
                        "num_rows": len(normalized_rows),
                        "num_cols": max_cols,
                    }
                    table_data.append(table_info)

                    # Save as CSV
                    csv_path = output_dir / f"{pdf_name}_page{page_num}_table{table_idx}.csv"
                    with open(csv_path, "w", encoding="utf-8") as f:
                        f.write(",".join(header) + "\n")
                        for row in normalized_rows:
                            # Escape commas in values
                            escaped = [f'"{cell}"' if "," in cell or '"' in cell else cell for cell in row]
                            f.write(",".join(escaped) + "\n")
                    print(f"    Table {table_idx}: {len(normalized_rows)} rows x {max_cols} cols -> {csv_path.name}")

    # Save all tables as single JSON
    json_path = output_dir / f"{pdf_name}_tables.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(table_data, f, indent=2, ensure_ascii=False)
    print(f"\n  All tables saved to: {json_path}")

    return table_data


def extract_text_content(pdf_path, output_dir):
    """Extract text content from PDF, organized by page."""
    pdf_name = pdf_path.stem
    text_data = {}

    print(f"\n{'='*80}")
    print(f"Extracting text from: {pdf_path.name}")
    print(f"{'='*80}")

    with pdfplumber.open(pdf_path) as pdf:
        for page_num, page in enumerate(pdf.pages, start=1):
            text = page.extract_text()
            if text:
                text_data[f"page_{page_num}"] = text

    # Save full text
    txt_path = output_dir / f"{pdf_name}_full_text.txt"
    with open(txt_path, "w", encoding="utf-8") as f:
        for page_key, text in text_data.items():
            f.write(f"\n\n{'='*80}\n{page_key.upper()}\n{'='*80}\n\n")
            f.write(text)
    print(f"  Full text saved to: {txt_path}")

    return text_data


def extract_key_carbon_metrics(text_data_volume_ii):
    """
    Attempt to extract key carbon stock metrics from Volume II text.
    This is a heuristic - actual values depend on PDF content structure.
    """
    metrics = {
        "total_carbon_stock": None,
        "agb_total": None,
        "bgb_total": None,
        "litter_carbon": None,
        "deadwood_carbon": None,
        "soc_0_30cm": None,
        "soc_0_100cm": None,
        "carbon_by_forest_type": {},
        "units": None,
    }

    # Search for common patterns in carbon reporting
    carbon_keywords = ["carbon stock", "carbon density", "total carbon", "million tonnes", 
                       "Mg C ha", "t C ha", "tCO2", "carbon pool"]

    print(f"\n{'='*80}")
    print("Searching for key carbon metrics in Volume II...")
    print(f"{'='*80}")

    for page_key, text in text_data_volume_ii.items():
        text_lower = text.lower()

        # Look for pages mentioning carbon stock totals
        if any(kw in text_lower for kw in carbon_keywords):
            # Check for numeric values with units
            import re
            # Pattern: number followed by unit indicators
            patterns = [
                r'([\d,]+\.?\d*)\s*(?:million|M|Mg|t|tonnes?)\s*(?:tonnes?|Mg|tC|t\s*C)',
                r'total.*?carbon.*?([\d,]+\.?\d*)',
                r'carbon.*?stock.*?([\d,]+\.?\d*)',
            ]

            for pattern in patterns:
                matches = re.findall(pattern, text_lower)
                if matches:
                    print(f"\n  {page_key}: Found potential match for pattern '{pattern}'")
                    for match in matches[:5]:  # Limit output
                        print(f"    -> {match}")

    return metrics


def generate_summary_report(volume_i_tables, volume_ii_tables, output_dir):
    """Generate a human-readable summary of extracted data."""
    summary_path = output_dir / "NFI_extraction_summary.md"

    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("# Bhutan NFI Reports - Extracted Data Summary\n\n")
        f.write("## Volume I: State of Forest Report 2023\n\n")
        f.write(f"- **Total tables extracted**: {len(volume_i_tables)}\n")
        f.write("- **Key content**: Forest area statistics, forest cover change, Dzongkhag-level data\n\n")
        f.write("### Tables by Page:\n\n")
        f.write("| Page | Table | Rows | Cols |\n")
        f.write("|------|-------|------|------|\n")
        for t in volume_i_tables:
            f.write(f"| {t['page']} | {t['table_index']} | {t['num_rows']} | {t['num_cols']} |\n")

        f.write("\n---\n\n")
        f.write("## Volume II: State of Forest Carbon Report 2023\n\n")
        f.write(f"- **Total tables extracted**: {len(volume_ii_tables)}\n")
        f.write("- **Key content**: Carbon stock totals by pool, forest type, and administrative unit\n\n")
        f.write("### Tables by Page:\n\n")
        f.write("| Page | Table | Rows | Cols |\n")
        f.write("|------|-------|------|------|\n")
        for t in volume_ii_tables:
            f.write(f"| {t['page']} | {t['table_index']} | {t['num_rows']} | {t['num_cols']} |\n")

        f.write("\n---\n\n")
        f.write("## Next Steps for Integration\n\n")
        f.write("1. Review extracted CSV files to identify carbon stock tables\n")
        f.write("2. Map table columns to pipeline output variables\n")
        f.write("3. Use Volume II totals as validation benchmarks for pipeline outputs\n")
        f.write("4. Extract root-shoot ratios if reported (for BGB calibration)\n")
        f.write("5. Compare SOC estimates with SoilGrids-derived values\n")
        f.write("6. Use forest type areas for land cover validation\n")

    print(f"\n  Summary report saved to: {summary_path}")
    return summary_path


def main():
    parser = argparse.ArgumentParser(description="Extract data from Bhutan NFI reports")
    parser.add_argument("--output-dir", type=str, default="./extracted",
                        help="Output directory for extracted data")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(exist_ok=True)

    # Verify PDFs exist
    if not VOLUME_I.exists():
        print(f"ERROR: Volume I not found at {VOLUME_I}")
        sys.exit(1)
    if not VOLUME_II.exists():
        print(f"ERROR: Volume II not found at {VOLUME_II}")
        sys.exit(1)

    print("=" * 80)
    print("BHUTAN NFI REPORTS - DATA EXTRACTION")
    print("=" * 80)

    # Extract Volume I
    volume_i_tables = extract_all_tables(VOLUME_I, output_dir)
    volume_i_text = extract_text_content(VOLUME_I, output_dir)

    # Extract Volume II
    volume_ii_tables = extract_all_tables(VOLUME_II, output_dir)
    volume_ii_text = extract_text_content(VOLUME_II, output_dir)

    # Attempt to extract key carbon metrics
    carbon_metrics = extract_key_carbon_metrics(volume_ii_text)

    # Generate summary report
    generate_summary_report(volume_i_tables, volume_ii_tables, output_dir)

    # Save all metadata as JSON
    metadata = {
        "volume_i": {
            "pdf": VOLUME_I.name,
            "tables_count": len(volume_i_tables),
            "text_pages": len(volume_i_text),
        },
        "volume_ii": {
            "pdf": VOLUME_II.name,
            "tables_count": len(volume_ii_tables),
            "text_pages": len(volume_ii_text),
            "carbon_metrics_extracted": carbon_metrics,
        },
        "output_directory": str(output_dir),
    }

    metadata_path = output_dir / "extraction_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*80}")
    print("EXTRACTION COMPLETE")
    print(f"{'='*80}")
    print(f"\nOutput directory: {output_dir.absolute()}")
    print(f"  - Volume I tables: {len(volume_i_tables)}")
    print(f"  - Volume II tables: {len(volume_ii_tables)}")
    print(f"  - Summary report: NFI_extraction_summary.md")
    print(f"  - Metadata: extraction_metadata.json")


if __name__ == "__main__":
    main()
