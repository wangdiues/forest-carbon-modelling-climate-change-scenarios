# Forest Carbon Project: Brutal Red-Team Plan

**Date:** 2026-04-11
**Purpose:** Prepare this project for a hostile, methods-heavy peer review.
**Standard:** assume reviewers are skeptical, technically strong, and actively looking for weak inference, overclaiming, leakage, hidden assumptions, and irreproducibility.

## Core Rule

Do not ask, "Can this be published?"

Ask:

- What would let a reviewer reject this in one paragraph?
- What result here is fragile?
- What claim is larger than the evidence?
- What number in the paper would be hardest to defend line-by-line?

If you cannot answer those cleanly, the work is not submission-ready.

## Current Verdict

Right now, this project is **not defensible as a flagship climate-carbon paper**.

The repository has promise, but a strong reviewer could currently attack it on:

- reproducibility
- geospatial correctness
- weak model design
- invalid validation design
- ad hoc ensemble logic
- mismatch between manuscript scope and implemented methods
- missing uncertainty analysis
- incomplete data governance and provenance

If submitted in its current form with the full concept claims, it would be vulnerable to rejection on methodology alone.

## Non-Negotiable Submission Gates

If any item below fails, **do not submit**.

### Gate 1: The repository must run cleanly

Reject if:

- the pipeline crashes on a standard run
- provenance manifests are incomplete
- tests require manual path hacks
- outputs cannot be regenerated from a clean environment

Current status:

- Fails. Manifest finalization is broken.
- Fails. Tests do not run cleanly without path intervention.

### Gate 2: Carbon totals must be geospatially correct

Reject if:

- pixel area is computed from geographic degrees
- totals depend on mixed or inconsistent CRS handling
- national summaries cannot be traced back to valid area-weighted rasters

Current status:

- Fails. Present carbon accounting is vulnerable because the main rasters are in `EPSG:4326` while area is computed from affine resolution directly.

### Gate 3: Claims must not exceed implementation

Reject if:

- the title says 2014-2100 climate-driven projections but the code only supports historical mapping
- the paper claims SOC, disturbance, or uncertainty propagation without implemented workflows
- the methods section describes Bayesian or mechanistic features that are not actually used

Current status:

- Fails. The concept document is substantially more ambitious than the implemented code.

### Gate 4: Validation must survive a skeptical reviewer

Reject if:

- random `KFold` is used on spatially autocorrelated data
- "R2" is actually correlation-squared
- no independent or spatially separated evaluation exists
- high performance disappears once spatial leakage is removed

Current status:

- Fails. The current ensemble validation is not spatially defensible.

### Gate 5: The main model must be better than a naive baseline

Reject if:

- the main AGB projection is effectively a weak regression with little explanatory power
- performance is not materially better than simple baselines
- model choice is based on convenience instead of comparison

Current status:

- Fails. The current AGB-EVI projection is too weak to anchor a strong paper.

### Gate 6: Uncertainty must be quantified

Reject if:

- only point predictions are reported
- uncertainty is discussed qualitatively but not propagated quantitatively
- scenario spread, model uncertainty, and conversion uncertainty are collapsed into a single deterministic map

Current status:

- Fails. Uncertainty propagation is not implemented.

## The Harshest Truths

These are the statements you should assume a strong reviewer is already thinking.

### 1. "This looks like a concept paper pretending to be a completed modeling paper."

That is the biggest risk in the current state.

The concept is excellent. The implemented evidence base is not yet at the same level.

### 2. "The validation may be inflated by spatial autocorrelation."

If your training and testing points are geographically mixed, the performance will look better than the real generalization ability.

Until spatial block CV is implemented, your validation is suspect.

### 3. "The ensemble is not a principled ensemble."

A hardcoded reference `R2` is not enough.

If reviewers notice that one side of the fusion is weighted using an assumed score instead of measured performance, they will question the entire fusion logic.

### 4. "The short-horizon AGB projection model is not biologically convincing."

A single global coefficient from EVI change to AGB change is too crude unless you show:

- strong empirical support
- clear ecological justification
- robustness across strata
- superiority over alternatives

Right now that burden is not met.

### 5. "The carbon totals may be numerically wrong even if the maps look plausible."

This is the kind of hidden bug that destroys trust quickly.

Pretty rasters do not rescue incorrect area accounting.

### 6. "The project is over-scoped."

Trying to publish AGB, BGB, SOC, disturbance, CMIP6 futures, uncertainty decomposition, and policy relevance all at once is risky unless every piece is genuinely complete.

Over-scoping is one of the fastest ways to get rejected.

## Red-Team Standard for a Defensible Paper

To make this hard to attack, the paper must satisfy all of the following.

## A. Scope Discipline

Choose one of these and commit:

### Option A: Historical paper only

- Bhutan historical AGB/BGB/carbon mapping
- historical NPP trends
- strong spatial validation
- uncertainty on historical estimates

This is the safer paper.

### Option B: Full future projection paper

- historical mapping
- climate sensitivity modeling
- CMIP6 projection engine
- SOC
- disturbance
- uncertainty propagation
- extrapolation diagnostics

This is much harder and should not be attempted unless all modules are implemented and tested.

**Red-team recommendation:** do not submit a future projection paper until the historical paper is already defensible on its own.

## B. Model Selection Protocol

You need a documented protocol that compares:

- naive baseline
- current EVI-based method
- Random Forest
- Gradient boosting
- GAM or hierarchical GAM
- stratified models by forest type or elevation

Required evidence:

- identical train/test design across models
- spatial CV
- overall and stratified metrics
- bias analysis
- residual diagnostics

Submission rule:

- if the chosen model is not clearly superior or clearly more interpretable, do not use it as the headline model

## C. Validation Protocol

Minimum standard:

- spatial block cross-validation
- block design justified
- no leakage across nearby training/testing units
- results reported by forest type
- results reported by elevation band
- results reported by biomass class
- explicit bias in high-biomass and low-biomass regimes

Reviewer-proof standard:

- external validation tier or temporal holdout where feasible
- sensitivity to block size
- uncertainty calibration

## D. Uncertainty Protocol

Minimum standard:

- biomass prediction uncertainty
- root:shoot uncertainty
- carbon fraction sensitivity
- climate ensemble spread for future runs

Reviewer-proof standard:

- full propagation to maps and summaries
- interval coverage diagnostics
- variance decomposition by source

## E. Data Provenance Protocol

Every major input in the paper must have:

- source
- acquisition date
- original resolution
- processed resolution
- CRS
- units
- preprocessing steps
- checksum or immutable version reference

Submission rule:

- if a reviewer asked where a single raster came from, you should be able to answer in under one minute

## F. Reproducibility Protocol

Before submission, a clean rerun must regenerate:

- main tables
- all main figures
- all validation outputs
- all map products used in the manuscript

Submission rule:

- if figure generation requires manual GIS edits, the paper is not ready

## Hard Rejection Triggers

If any of these remain true, assume rejection risk is high.

- The manuscript title still says "2014-2100" without actual implemented future projections.
- The manuscript says "ecosystem carbon" but SOC/deadwood/litter are missing.
- The methods say "R2" where the code uses correlation squared.
- Spatial CV is absent.
- Area-weighted national totals are still based on geographic degrees.
- The pipeline still fails on a standard run.
- The dataset manifest still contradicts the actual repository.
- The main AGB model still has weak or near-zero explanatory power.

## What a Strong Reviewer Will Ask

Prepare written answers before submission for each of these:

1. Why is this model structure ecologically appropriate?
2. How did you prevent spatial leakage?
3. Why should EVI or your selected predictors explain biomass change in this landscape?
4. How sensitive are results to forest type, elevation, and high-biomass saturation?
5. What is the independent evidence that the ensemble improves over each input source?
6. How is uncertainty propagated into national totals?
7. Where are the predictions extrapolating beyond the training climate envelope?
8. Which outputs are measured, inferred, or scenario-based?
9. Which claims are robust to alternative model choices?
10. Can the full paper package be regenerated from the repository?

If any answer is weak, the paper is not hardened enough.

## Recommended Order of Work

This is the harsh order, not the comfortable order.

1. Fix reproducibility failures.
2. Fix area and CRS correctness.
3. Reconcile config, docs, and real data.
4. Rebuild validation with spatial CV.
5. Rebuild model selection and historical modeling.
6. Add historical uncertainty.
7. Decide whether to stop at a historical paper or continue.
8. Only then implement future projections and SOC.
9. Freeze scope.
10. Write the manuscript from the implemented workflow, not from the concept note.

## 10/10 Standard

This project becomes `10/10` only when:

- a hostile reviewer cannot find a mismatch between claims and code
- a methods reviewer cannot puncture the validation design
- a geospatial reviewer cannot find accounting errors
- a reproducibility reviewer can rerun the core workflow
- a domain reviewer sees ecological plausibility, not just machine learning
- uncertainty is visible, quantified, and honestly discussed

## Final Instruction to Yourself

Do not try to impress reviewers with breadth.

Impress them with:

- scope discipline
- numerical correctness
- transparent assumptions
- strong validation
- honest uncertainty
- exact reproducibility

That is how you produce a paper that is difficult to question.
