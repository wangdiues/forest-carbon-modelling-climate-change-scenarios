# Forest Carbon Modelling Gemini CLI Mandates

# Scientific Integrity
- NEVER alter modelling logic, parameters, or thresholds unless explicitly instructed.
- NEVER edit anything under `data/raw/`.
- All changes must be additive (verification, structure, tooling only).
- NEVER suppress errors; fix root causes.
- Preserve numerical integrity exactly.

# Carbon Pool Standards
- Explicitly track AGB, BGB, and SOC.
- Centralize carbon fraction (e.g., 0.47) and CO2e conversion (x 44/12).
- All outputs MUST state units (t/ha, tC/ha, CO2e).

# Reproducibility
- Enforce deterministic seeds for all stochastic steps (e.g., `set.seed()`).
- Require environment pinning (renv.lock or requirements.txt).
- Version outputs using timestamp + git hash.
- Prevent silent overwriting of previous results.

# Workflow Discipline
- Research -> Strategy -> Execution lifecycle for all changes.
- Use subagents for repo-wide audits and scientific reviews.
- Maintain clear context between unrelated tasks.
- Move reference material to Skills to keep context small.

# Verification
After any modification, run:
- `scripts/run_smoke_test.ps1`
- `scripts/run_sanity_checks.ps1`
Report: files changed + commands run + pass/fail status.
Verification is the ONLY path to finality.
