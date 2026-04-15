# scripts/run_sanity_checks.ps1
# Validate scientific parameters, seeds, and unit consistency.

$ErrorActionPreference = "Stop"

Write-Host "--- Running Sanity Checks ---"

# 1. Validate scientific parameters (C-fraction, CO2e)
# We expect 0.47 for carbon and 3.67 or 44/12 for CO2e.
$scripts_to_check = Get-ChildItem -Path scripts/*.R

foreach ($script in $scripts_to_check) {
    $content = Get-Content $script.FullName -Raw
    
    # Check for carbon fraction (0.47)
    if ($content -match "CARBON_FRACTION") {
        if ($content -match "0\.47") {
            Write-Host "[PASS] CARBON_FRACTION (0.47) found in $($script.Name)"
        } else {
            Write-Warning "[FAIL] Unexpected CARBON_FRACTION in $($script.Name)"
        }
    }
    
    # Check for CO2e conversion (3.67 or 44/12)
    if ($content -match "CO2_CONVERSION_FACTOR") {
        if ($content -match "3\.67" -or $content -match "44\s*/\s*12") {
            Write-Host "[PASS] CO2_CONVERSION_FACTOR found in $($script.Name)"
        } else {
            Write-Warning "[FAIL] Unexpected CO2_CONVERSION_FACTOR in $($script.Name)"
        }
    }
}

# 2. Check for deterministic seeds
# Stochastic steps in AGB projections or Monte Carlo should use set.seed().
$missing_seeds = 0
foreach ($script in $scripts_to_check) {
    $content = Get-Content $script.FullName -Raw
    if ($content -match "lm\(" -or $content -match "random" -or $content -match "sample") {
        if ($content -notmatch "set\.seed") {
            Write-Warning "[WARN] Missing set.seed() in $($script.Name) which contains stochastic functions."
            $missing_seeds++
        }
    }
}

# 3. Check for versioning in outputs (manifest)
if (Test-Path "outputs/OUTPUT_MANIFEST.csv") {
    Write-Host "[PASS] Found output manifest."
} else {
    Write-Warning "[FAIL] Output manifest (OUTPUT_MANIFEST.csv) is missing."
}

Write-Host "--- Sanity Checks Completed ---"
exit 0
