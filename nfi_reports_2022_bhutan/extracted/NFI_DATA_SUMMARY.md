# Bhutan NFI Reports - Extracted Data Summary

## Extraction Completed: 2026-04-12

### Volume I: State of Forest Report 2023
- **Total pages**: 190
- **Tables extracted**: ~177 tables
- **Key content**: Forest area statistics, forest cover change, Dzongkhag-level data, forest type classifications

### Volume II: State of Forest Carbon Report 2023
- **Total pages**: 127
- **Tables extracted**: ~195 tables
- **Key content**: Carbon stock totals by pool, forest type, Dzongkhag, and elevation

---

## KEY NFI CARBON STOCK TOTALS (Volume II, 2023)

### National Carbon Stock Summary

**Total Forest Carbon Stock: 645.12 million tonnes C (±4% MoE)**

#### By Carbon Pool:

| Pool | Biomass (tonnes/ha) | Carbon (tonnes/ha) | Total Biomass (M tonnes) | Total Carbon (M tonnes) | MoE % |
|------|-------------------|-------------------|------------------------|-----------------------|-------|
| **AGB - Trees** | 241 ± 14 | 113.74 | 657.15 | **308.86** | 6% |
| AGB - Shrubs | 1.61 ± 0.27 | 0.76 | 4.72 | 2.22 | 16% |
| AGB - Herbs | 0.71 ± 0.15 | 0.33 | 2.07 | 0.97 | 21% |
| AGB - Saplings | 26 ± 10 | 12.22 | 72.31 | 33.99 | 39% |
| **BGB - Tree Roots** | 64.46 ± 5 | 30.30 | 157.41 | **73.98** | 5.4% |
| BGB - Sapling roots | 8.88 ± 3.8 | 4.17 | 22.08 | 10.38 | 34.5% |
| **Litter** | 13.25 ± 2 | 6.23 | 39.03 | **18.34** | 16% |
| **Dead Wood (CWD)** | 6.44 ± 3 | 3.03 | 18.14 | **8.53** | 41% |
| **Soil (0-30cm)** | - | - | - | **187.85** | 8% |

**Note**: Carbon fraction = 0.47 (IPCC default)

#### Key Ratios Derived from NFI:
- **Tree BGB/AGB ratio (carbon)**: 73.98 / 308.86 = **0.24** (root-shoot ratio)
- **Litter/AGB ratio (carbon)**: 18.34 / 308.86 = **0.059**
- **CWD/AGB ratio (carbon)**: 8.53 / 308.86 = **0.028**
- **SOC (0-30cm) / AGB ratio**: 187.85 / 308.86 = **0.61**

---

### Carbon Stock by Forest Type (Million Tonnes C)

| Forest Type | AGB | BGB | CWD | Litter | SOC | **Total** |
|------------|-----|-----|-----|--------|-----|-----------|
| CBFr (Cool Broadleaved) | 92.85 | 24.05 | 3.01 | 5.99 | 63.25 | **189.15** |
| WBFr (Warm Broadleaved) | 56.11 | 14.62 | 1.66 | 3.83 | 36.86 | **113.07** |
| FIFr (Fir) | 49.68 | 12.96 | 2.31 | 4.42 | 41.27 | **110.64** |
| STFr (Subtropical) | 18.26 | 5.16 | 0.39 | 1.95 | 12.34 | **38.09** |
| HMFr (Hemlock-Mixed) | 15.98 | 4.14 | 1.05 | 1.06 | 12.09 | **34.32** |
| BPFr (Blue Pine) | 6.02 | 1.65 | 0.32 | 1.42 | 4.90 | **14.31** |
| EOFR (Ephemeral Open) | 4.80 | 1.24 | 0.06 | 0.23 | 3.36 | **9.69** |
| SPFr (Subalpine) | 4.88 | 1.25 | 0.13 | 0.09 | 3.83 | **10.17** |
| JRFr (Juniper/Rhododendron) | 2.53 | 0.71 | 0.06 | 0.27 | 6.46 | **10.03** |
| CPFr (Chir Pine) | 3.62 | 1.03 | 0.13 | 0.61 | 2.10 | **7.49** |

---

### Carbon Stock by Dzongkhag (Million Tonnes C - Top 13 shown)

| Dzongkhag | AGB | BGB | CWD | Litter | SOC | **Total** |
|-----------|-----|-----|-----|--------|-----|-----------|
| Lhuentse | 19.89 | 5.12 | 0.45 | 0.71 | 12.57 | **38.75** |
| Bumthang | 14.40 | 3.80 | 1.05 | 2.11 | 12.85 | **34.20** |
| Mongar | 17.06 | 4.48 | 0.34 | 0.77 | 11.49 | **34.14** |
| Haa | 13.17 | 3.45 | 0.48 | 0.97 | 13.44 | **31.52** |
| Dagana | 13.50 | 3.60 | 0.65 | 1.03 | 10.94 | **29.71** |
| Chhukha | 12.24 | 3.33 | 0.23 | 2.36 | 9.08 | **27.24** |
| Sarpang | 11.62 | 3.12 | 0.49 | 0.87 | 8.93 | **25.02** |
| Samdrup Jongkhar | 11.03 | 3.02 | 0.32 | 0.77 | 5.74 | **20.88** |
| Punakha | 8.56 | 2.29 | 0.26 | 0.39 | 7.58 | **19.07** |
| Paro | 6.92 | 1.80 | 0.27 | 0.79 | 6.29 | **16.06** |
| Samtse | 6.26 | 1.73 | 0.12 | 0.47 | 5.88 | **14.48** |
| Pemagatshel | 5.27 | 1.46 | 0.08 | 0.62 | 3.42 | **10.85** |
| Gasa | 5.55 | 1.42 | 0.14 | 0.60 | 4.98 | **12.69** |

---

## HOW TO USE IN YOUR PIPELINE

### 1. **Validation Benchmarks** (Stage 6 & New Stage 11)

Update the `nfi_benchmark_comparison.py` script with these official values:

```python
self.nfi_benchmarks = {
    "agb_carbon_tg": 308.86,  # Million tonnes C = Tg C
    "bgb_carbon_tg": 73.98,
    "litter_carbon_tg": 18.34,
    "deadwood_carbon_tg": 8.53,
    "soc_0_30cm_tg": 187.85,
    "total_carbon_stock_tg": 645.12,
}
```

### 2. **Root-Shoot Ratio Calibration** (Stage 2 - BGB Estimation)

Current pipeline uses IPCC default ratios. NFI-derived national ratio:
- **Bhutan-specific RSR (carbon basis)**: 0.24
- Compare with your current config values in `config/scenarios.yaml`

Forest-type-specific RSRs can be calculated from the forest type table above.

### 3. **Litter & Deadwood Pool Calibration** (Stage 8 - Disturbance)

NFI provides official estimates:
- Litter carbon: 18.34 Tg C
- Deadwood carbon: 8.53 Tg C

Use these to validate your IPCC Tier 1 litter/deadwood calculations.

### 4. **SOC Validation** (Stage 7 - SOC Modeling)

NFI SOC (0-30cm): 187.85 Tg C

Compare this against your SoilGrids-derived SOC estimates. If your pipeline uses SoilGrids 0-30cm, this is the direct benchmark.

### 5. **Forest Type Classification Validation**

Use the forest type carbon stock table to:
- Validate your land cover classification outputs
- Check if your forest type areas match NFI proportions
- Calibrate carbon density values by forest type

### 6. **Uncertainty Benchmarking** (Stage 10 - Uncertainty)

NFI reports Margin of Error (MoE) for each pool:
- AGB: 6%
- BGB: 5.4%
- Litter: 16%
- Deadwood: 41%
- SOC: 8%
- Total: 4%

Compare these with your Monte Carlo uncertainty ranges.

---

## EXTRACTED FILES IN `./extracted/` DIRECTORY

### Key Tables to Review:

| File | Content |
|------|---------|
| `..._page20_table0.csv` | **National carbon stock totals by pool** |
| `..._page21_table0.csv` | Total forest carbon stock summary |
| `..._page53_table0.csv` | Carbon by Dzongkhag (million tonnes) |
| `..._page57_table0.csv` | Carbon by forest type (tonnes/ha) |
| `..._page59_table0.csv` | Carbon by elevation class |
| `..._page64_table0.csv` | AGB increment by Dzongkhag |
| `..._page82_table2.csv` | AGB carbon by species |
| `..._page106_table2.csv` | Carbon pool totals by forest type |

### Full Text Files:
- `National-Forest-Inventory-Volume-I_State-of-Forest-Report-2023_full_text.txt`
- `National-Forest-Inventory-Volume-II_State-of-Forest-Carbon-Report-2023_full_text.txt`

---

## NEXT STEPS

1. **Populate NFI benchmarks** in `nfi_benchmark_comparison.py` with values above
2. **Run benchmark comparison** after your next pipeline run:
   ```bash
   cd nfi_reports_bhutan
   python nfi_benchmark_comparison.py --nfi-data ./extracted --pipeline-output ../outputs/runs/latest
   ```
3. **Review root-shoot ratios** and compare with `config/scenarios.yaml`
4. **Calibrate litter/deadwood** IPCC Tier 1 estimates against NFI values
5. **Document findings** in your manuscript comparing pipeline vs NFI estimates

---

## PIPELINE INTEGRATION CHECKLIST

- [ ] Update `nfi_benchmarks` dictionary in comparison script
- [ ] Compare pipeline AGB output vs 308.86 Tg C
- [ ] Compare pipeline BGB output vs 73.98 Tg C (or RSR = 0.24)
- [ ] Compare pipeline SOC vs 187.85 Tg C (0-30cm)
- [ ] Validate litter carbon ~18.34 Tg C
- [ ] Validate deadwood carbon ~8.53 Tg C
- [ ] Check forest type stratification matches NFI proportions
- [ ] Compare uncertainty ranges with NFI MoE values
- [ ] Document discrepancies and calibration actions

---

**Reference**: Bhutan Department of Forests and Park Services (DoFPS). 2023. 
National Forest Inventory, Volume I & II. Thimphu, Bhutan.
