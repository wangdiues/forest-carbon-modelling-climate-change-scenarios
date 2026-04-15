# Bhutan NFI Reports - Data & Integration Tools

This directory contains Bhutan's National Forest Inventory (NFI) reports and tools for integrating them into your forest carbon modelling pipeline.

## Contents

### Source PDFs
- `National-Forest-Inventory-Volume-I_State-of-Forest-Report-2023.pdf` (190 pages)
- `National-Forest-Inventory-Volume-II_State-of-Forest-Carbon-Report-2023.pdf` (127 pages)

### Extracted Data (`./extracted/`)
- **372 CSV tables** from both volumes
- **Full text extracts** (TXT format)
- **NFI_DATA_SUMMARY.md** - Key carbon stock totals and integration guide
- **nfi_benchmarks.yaml** - Official NFI values for pipeline validation

### Python Scripts

#### 1. `extract_nfi_data.py`
Extracts all tables and text from NFI PDF reports.

**Usage:**
```bash
cd E:\forest_carbon_modelling_climate_change_scenarios\nfi_reports_bhutan
E:\forest_carbon_modelling_climate_change_scenarios\.venv\Scripts\python.exe extract_nfi_data.py --output-dir ./extracted
```

**Output:**
- Individual CSV files for each table (organized by page number)
- JSON files with all tables per volume
- Full text extracts

**Status:** ✅ Complete - 372 tables extracted

---

#### 2. `nfi_benchmark_comparison.py`
Compares pipeline outputs against NFI official carbon stock totals.

**Usage:**
```bash
cd E:\forest_carbon_modelling_climate_change_scenarios\nfi_reports_bhutan
E:\forest_carbon_modelling_climate_change_scenarios\.venv\Scripts\python.exe nfi_benchmark_comparison.py \
  --nfi-data ./extracted \
  --pipeline-output ../outputs/runs/latest
```

**Output:**
- Comparison table (NFI vs Pipeline)
- Bar chart visualization
- Markdown report with interpretation
- CSV with detailed comparison

**Before running:** Populate the `nfi_benchmarks` dictionary with values from `extracted/NFI_DATA_SUMMARY.md`

**Status:** ✅ Ready for integration

---

#### 3. `nfi_config_extractor.py`
Searches extracted tables for calibration parameters (root-shoot ratios, forest type areas, etc.)

**Usage:**
```bash
cd E:\forest_carbon_modelling_climate_change_scenarios\nfi_reports_bhutan
E:\forest_carbon_modelling_climate_change_scenarios\.venv\Scripts\python.exe nfi_config_extractor.py \
  --extracted-dir ./extracted \
  --output ./extracted
```

**Output:**
- `nfi_parameters.yaml` - Extracted parameters (needs manual review)
- `nfi_manual_review_checklist.yaml` - Checklist for values to extract manually

**Status:** ✅ Complete - run extraction, review output tables for specific values

---

## Key NFI Values for Pipeline Calibration

### National Carbon Stock Totals (Volume II, 2023)

| Pool | Value (Tg C) | MoE % |
|------|-------------|-------|
| **Total Forest Carbon** | **645.12** | **4%** |
| AGB (Trees) | 308.86 | 6% |
| BGB (Tree Roots) | 73.98 | 5.4% |
| Litter | 18.34 | 16% |
| Dead Wood (CWD) | 8.53 | 41% |
| Soil (0-30cm) | 187.85 | 8% |

### Derived Ratios
- **Root-Shoot Ratio (BGB/AGB)**: 0.24
- **Litter/AGB**: 0.059
- **CWD/AGB**: 0.028
- **SOC/AGB**: 0.61

---

## Integration Workflow

### Step 1: Extract NFI Data (Complete ✅)
```bash
python extract_nfi_data.py --output-dir ./extracted
```

### Step 2: Review Extracted Tables
See `extracted/NFI_DATA_SUMMARY.md` for key values already extracted.

### Step 3: Calibrate Pipeline Parameters

#### Update Root-Shoot Ratios (Stage 2)
In `config/scenarios.yaml`, compare current RSR values with NFI-derived ratio of 0.24.

#### Validate SOC Estimates (Stage 7)
Compare your SoilGrids-derived SOC against NFI value of 187.85 Tg C (0-30cm).

#### Calibrate Litter/Deadwood (Stage 8)
Use NFI values:
- Litter: 18.34 Tg C
- Deadwood: 8.53 Tg C

### Step 4: Run Pipeline
```bash
forest-carbon run --config config/scenarios.yaml
```

### Step 5: Benchmark Against NFI
```bash
python nfi_benchmark_comparison.py \
  --nfi-data ./extracted \
  --pipeline-output ../outputs/runs/<latest-run>
```

### Step 6: Review Comparison Report
Check `extracted/benchmark_results/nfi_benchmark_report.md` for:
- Discrepancies between pipeline and NFI
- Which pools are over/under-estimated
- Recommendations for calibration

---

## Pipeline Stage Integration Points

| Pipeline Stage | NFI Integration | Status |
|---------------|-----------------|--------|
| Stage 2: BGB Estimation | Calibrate RSR with NFI ratio (0.24) | ⏳ Pending |
| Stage 6: Validation | Add NFI plot-level validation | ✅ Implemented |
| Stage 7: SOC Modeling | Validate against 187.85 Tg C | ⏳ Pending |
| Stage 8: Disturbance | Validate litter/deadwood pools | ⏳ Pending |
| Stage 10: Uncertainty | Compare with NFI MoE values | ⏳ Not implemented |
| **New Stage 11** | NFI benchmark comparison | ✅ Script ready |

---

## Dependencies

Installed in project venv (`E:\forest_carbon_modelling_climate_change_scenarios\.venv`):
- `pdfplumber` - PDF table/text extraction
- `pypdfium2` - PDF rendering backend
- `pdfminer.six` - PDF text extraction

Additional dependencies (already in project):
- `pandas`, `numpy` - Data manipulation
- `matplotlib` - Visualization
- `pyyaml` - YAML config files

---

## File Structure

```
nfi_reports_bhutan/
├── National-Forest-Inventory-Volume-I_State-of-Forest-Report-2023.pdf
├── National-Forest-Inventory-Volume-II_State-of-Forest-Carbon-Report-2023.pdf
├── extract_nfi_data.py              # PDF extraction script
├── nfi_benchmark_comparison.py      # Pipeline validation script
├── nfi_config_extractor.py          # Parameter extraction script
├── README.md                        # This file
└── extracted/
    ├── NFI_DATA_SUMMARY.md          # ⭐ KEY FILE - extracted values & guide
    ├── nfi_benchmarks.yaml          # Official NFI values for validation
    ├── *.csv                        # Individual table extracts (372 files)
    ├── *_full_text.txt              # Full text extracts
    └── *_tables.json                # All tables in JSON format
```

---

## Next Actions

1. ✅ **Extraction complete** - 372 tables from both volumes
2. ✅ **Summary created** - `extracted/NFI_DATA_SUMMARY.md` has all key values
3. ⏳ **Populate benchmarks** - Update `nfi_benchmark_comparison.py` with NFI values
4. ⏳ **Run comparison** - Execute after next pipeline run
5. ⏳ **Calibrate parameters** - Update RSR, litter, deadwood in config
6. ⏳ **Document findings** - Add comparison to manuscripts

---

## References

Bhutan Department of Forests and Park Services (DoFPS). 2023. 
National Forest Inventory, Volume I: State of Forest Report. Thimphu, Bhutan.

Bhutan Department of Forests and Park Services (DoFPS). 2023. 
National Forest Inventory, Volume II: State of Forest Carbon Report. Thimphu, Bhutan.

---

**Created**: 2026-04-12  
**Tools**: pdfplumber 0.11.9, Python 3.x  
**Project**: Forest Carbon Modelling & Climate Change Scenarios, Bhutan
