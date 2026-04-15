# Full Paper Blueprint

**Project:** Forest Carbon Modelling for Bhutan  
**Date:** 2026-04-11  
**Purpose:** Provide a full draftable manuscript blueprint built from the project concept, novelty plan, and red-team review.

## 1. Strategic Positioning

This manuscript should be written as a **high-rigor scientific paper**, not as:

- a software project summary
- a data inventory report
- a policy note with maps
- a methods wishlist

The paper must present one clear contribution:

**Bhutan is an under-studied but globally important mountain forest carbon system, and this study provides a reproducible, spatially validated, ecologically stratified, and uncertainty-aware assessment of forest carbon stocks and their climate sensitivity.**

That sentence is the backbone of the paper.

## 2. Scope Decision

Before drafting, choose one route.

### Route A: Historical paper

Use this route if future projections, SOC, disturbance, and uncertainty propagation are not all fully mature.

Core scope:

- AGB
- BGB
- biomass carbon
- historical NPP
- ecological gradients
- spatial validation
- historical uncertainty

### Route B: Flagship paper

Use this route only if all major components are fully implemented and defendable.

Core scope:

- historical biomass carbon
- climate sensitivity
- future CMIP6 projections
- uncertainty propagation
- extrapolation diagnostics
- possibly SOC and disturbance

**Recommended assumption for this blueprint:** write a flagship-ready blueprint, but keep clear decision points where the paper should be cut back to the historical route if the evidence is not strong enough.

## 3. Working Title Options

### Conservative historical title

**Spatially explicit estimation and validation of Bhutan's forest biomass carbon across forest types and elevation gradients**

### Strong flagship title

**Climate sensitivity and future trajectories of Bhutan's forest carbon across elevation gradients: a spatially validated, uncertainty-aware national assessment**

### More ecological title

**Forest carbon patterns and climate sensitivity in a Himalayan mountain system: a national-scale assessment for Bhutan**

## 4. Target Journal Positioning

This paper could be positioned toward journals interested in:

- biogeography and mountain ecology
- forest ecology and management
- environmental modeling
- remote sensing and carbon accounting

The manuscript should therefore balance:

- ecological interpretation
- spatial modeling rigor
- reproducibility
- policy relevance as a secondary strength

## 5. One-Sentence Contribution

Use this as a drafting anchor:

**This study develops a reproducible and spatially validated forest carbon framework for Bhutan that reveals how biomass carbon is structured across elevation and forest types, how reliably it can be estimated from inventory and remote-sensing data, and, where fully implemented, how climate change may alter these patterns under future scenarios.**

## 6. Main Research Questions

Use a disciplined set of research questions.

### Historical-only version

1. What is the spatial distribution and national total of Bhutan's forest biomass carbon?
2. How does biomass carbon vary across forest types and elevation gradients?
3. How accurately can biomass carbon be estimated under spatially independent validation?
4. How are biomass carbon patterns related to productivity and environmental gradients?

### Flagship version

Add:

5. How sensitive are Bhutan's forest carbon patterns to climatic variability?
6. How do projected carbon trajectories vary across forest types, elevation zones, and climate scenarios?
7. Where are future projections robust, and where do they enter high-uncertainty or novel climate space?

## 7. Main Claims the Paper Must Support

Do not write the paper until you know which claims are supportable.

### Claim 1

Bhutan's forest carbon is strongly structured by forest type and elevation.

### Claim 2

A reproducible, spatially explicit modeling workflow can estimate this structure with stronger local relevance than relying on global products alone.

### Claim 3

Model reliability varies across ecological strata, and this variation matters for interpretation and application.

### Claim 4

If the future analysis is included: climate impacts are spatially uneven and projection certainty is not uniform across Bhutan.

## 8. Abstract Blueprint

Use a structured abstract in six moves. Keep it to one paragraph unless the journal requires headings.

### Sentence 1: Context

State why mountain forest carbon matters and why Bhutan is a uniquely relevant system.

Template:

Bhutan is one of the few carbon-negative countries globally, yet the spatial structure, ecological controls, and future sensitivity of its forest carbon stocks remain insufficiently resolved at national scale.

### Sentence 2: Gap

State what previous work is missing.

Template:

Existing biomass products and regional analyses provide limited local validation, weak treatment of spatial dependence, and incomplete uncertainty characterization for this Himalayan mountain landscape.

### Sentence 3: What you did

State the workflow.

Template:

We combined forest inventory data, remote-sensing biomass and productivity datasets, topographic and land-cover information, and climate covariates to estimate Bhutan's forest biomass carbon using a reproducible and spatially validated modeling framework.

### Sentence 4: Validation

State the validation logic.

Template:

Model performance was evaluated using spatially independent cross-validation and stratified by forest type and elevation band to assess reliability across ecological zones.

### Sentence 5: Main results

State 3-4 results only.

Template:

Bhutan's carbon stocks were concentrated in specific forest-type and elevation combinations, model performance varied systematically across strata, and productivity and environmental gradients explained important components of this spatial structure.

### Sentence 6: Future results

Only include if fully supported.

Template:

Future scenario analysis further indicated that projected carbon change is spatially heterogeneous, with uncertainty increasing in climatically novel environments.

### Sentence 7: Significance

State why it matters beyond Bhutan.

Template:

These findings provide a scientifically defensible basis for carbon monitoring in Bhutan and offer a broader framework for forest carbon assessment in mountain systems where strong environmental gradients and spatial dependence complicate inference.

## 9. Keywords

Suggested keywords:

- forest carbon
- Bhutan
- Himalaya
- biomass
- spatial validation
- climate sensitivity
- remote sensing
- mountain ecology

## 10. Full Manuscript Skeleton

## Title Page

- Title
- Authors
- Affiliations
- Corresponding author
- Running title
- Keywords

## Abstract

Write from the blueprint above.

## 1. Introduction

The introduction should be 6-8 paragraphs. Each paragraph must have a job.

### Paragraph 1: Big scientific context

Purpose:

- establish why forest carbon matters
- establish why climate sensitivity matters
- establish why mountain systems matter

Do not:

- start with Bhutan immediately
- start with policy before science

### Paragraph 2: Why mountain systems are difficult

Purpose:

- explain why elevation gradients, heterogeneity, and ecological turnover complicate carbon estimation
- motivate the need for spatially explicit and ecologically stratified analysis

### Paragraph 3: Why Bhutan matters

Purpose:

- present Bhutan as scientifically valuable and policy-relevant
- mention carbon-negative status, forest dependence, topographic diversity, and MRV relevance

### Paragraph 4: What existing work has done

Purpose:

- summarize global biomass products
- summarize Himalayan or regional mountain forest carbon studies
- summarize climate-sensitive forest carbon studies

Keep it compact and comparative.

### Paragraph 5: What is missing

Purpose:

- identify the precise literature gap
- emphasize missing reproducibility, local validation, spatially independent validation, ecological stratification, and uncertainty

This paragraph should make the paper necessary.

### Paragraph 6: What this study does

Purpose:

- state the analytical framework
- mention inventory + remote sensing + ecological stratification + validation + uncertainty

### Paragraph 7: Main contributions

Write as 3-4 contributions, not a vague promise.

Template:

- provides a national-scale, reproducible biomass carbon workflow for Bhutan
- quantifies ecological variation across forest types and elevation zones
- evaluates predictive performance under spatially independent validation
- if included, assesses future climate sensitivity and projection uncertainty

### Paragraph 8: Research questions and paper roadmap

End with:

- numbered research questions
- one sentence saying how the paper is organized

## 2. Materials and Methods

The methods section must be written so that a skeptical reviewer can reconstruct the workflow mentally without reading code.

## 2.1 Study Area

Include:

- geography and boundaries
- elevation range
- climatic gradient
- forest cover context
- major forest types
- relevance for carbon science

### Figure support

- Study area map with elevation and administrative context

## 2.2 Data Sources

Break into subsections.

### 2.2.1 Inventory and reference data

- NFI plot data
- GEDI data
- what each contributes

### 2.2.2 Biomass and productivity products

- ESA biomass
- MODIS NPP
- EVI if retained

### 2.2.3 Topographic and land-cover covariates

- DEM
- slope
- aspect
- land cover
- forest type

### 2.2.4 Climate and future scenario data

Only if used:

- CMIP6 bioclims
- climate variables
- scenario time slices

### 2.2.5 Disturbance and additional carbon pools

Only if truly included.

For each dataset, report:

- source
- year or period
- spatial resolution
- CRS
- units
- role in analysis

### Table support

- Table 1: full data inventory

## 2.3 Data Preprocessing

This section should be rigorous and geospatially explicit.

Include:

- analysis CRS and rationale
- resolution and target grid
- raster alignment
- resampling rules by data type
- nodata handling
- forest mask definition
- ecological stratification logic
- calculation of pixel area

This section should directly neutralize geospatial correctness criticism.

## 2.4 Biomass Modeling Framework

This section is the core methods section.

### 2.4.1 Response variables

- AGB
- BGB
- carbon stock derived from biomass

### 2.4.2 Candidate predictors

- spectral
- productivity
- topographic
- land cover / forest type
- climate if used in historical models

### 2.4.3 Model candidates

Document what you compared:

- naive baseline
- current projection baseline if retained
- Random Forest
- gradient boosting
- GAM or hierarchical GAM
- other shortlisted model(s)

### 2.4.4 Model selection protocol

State:

- how candidate models were compared
- what validation framework was used
- what criterion selected the final model

### 2.4.5 Ensemble strategy

If ensemble retained, justify:

- why ensemble is needed
- how weights are derived
- how performance is benchmarked

Do not leave this as an ad hoc blend.

## 2.5 Belowground Biomass and Carbon Conversion

Include:

- root-to-shoot assumptions
- carbon fraction assumptions
- CO2e conversion
- uncertainty treatment of these assumptions

If SOC, litter, or deadwood are included, give each its own subsection.

## 2.6 Validation Strategy

This is one of the most important sections in the paper.

Include:

- spatial block CV design
- block size or logic
- strata evaluated
- metrics reported
- distinction between correlation and true explained variance
- residual and bias assessment

If independent validation exists, give it explicitly.

### Table support

- Table 2 or 3: validation metrics

## 2.7 Uncertainty Assessment

Include:

- predictive uncertainty
- conversion uncertainty
- uncertainty propagation into national totals
- future scenario spread if applicable
- interval calculation

If future projections are included, describe uncertainty in:

- climate inputs
- model structure
- projection novelty

## 2.8 Productivity and Climate Sensitivity Analysis

Explain:

- how NPP trends are estimated
- how productivity is linked to biomass patterns
- how climate sensitivity is assessed

If using GAM or related interpretable models, this section should bridge method and ecological interpretation.

## 2.9 Future Projection Framework

Include only if fully supported.

Document:

- historical training domain
- future climate inputs
- scenario definitions
- prediction transfer method
- disturbance treatment
- extrapolation or climate novelty diagnostics

## 2.10 Statistical Summaries and Mapping

State how results are summarized by:

- forest type
- elevation
- district
- protected status

Also state:

- uncertainty summaries
- figure generation workflow
- reproducibility and output versioning

## 3. Results

Do not make Results a software log. Organize them as scientific findings.

## 3.1 National Baseline of Forest Biomass Carbon

Purpose:

- establish the national picture
- provide headline totals
- show broad spatial distribution

Report:

- national biomass carbon total
- uncertainty interval
- broad spatial concentration patterns

### Figure support

- Figure 1: study area and ecological context
- Figure 2: national AGB / BGB / carbon maps

### Table support

- Table 2: national totals

## 3.2 Ecological Structure Across Forest Types and Elevation

Purpose:

- move from mapping to explanation

Report:

- how stocks differ across forest types
- how stocks vary by elevation bands
- whether there are forest type x elevation interactions

### Figure support

- Figure 3: elevation-carbon profile
- Figure 4: forest-type comparison

### Table support

- Table 3: stratified summaries

## 3.3 Model Performance and Spatial Reliability

Purpose:

- show the paper is methodologically defensible

Report:

- spatial CV performance
- bias
- weak and strong strata
- residual structure

### Figure support

- Figure 5: observed vs predicted
- Figure 6: residuals or bias by stratum

### Table support

- Table 4: validation metrics

## 3.4 Productivity and Environmental Controls

Purpose:

- connect biomass carbon with process-relevant gradients

Report:

- NPP spatial and temporal trends
- association of productivity with biomass patterns
- partial effects or driver importance of major variables

### Figure support

- Figure 7: NPP trends
- Figure 8: model interpretation or partial effects

## 3.5 Climate Sensitivity and Future Trajectories

Only include if fully supported.

Purpose:

- show where future change is expected
- show where uncertainty is high

Report:

- scenario contrasts
- most sensitive forest types / elevation zones
- high-uncertainty regions
- novel climate zones

### Figure support

- Figure 9: future change maps
- Figure 10: uncertainty and climate novelty

### Table support

- Table 5: scenario summaries

## 4. Discussion

The Discussion should interpret, compare, and qualify. It should not repeat results.

## 4.1 Principal Findings

Open with 1-2 paragraphs that synthesize the main findings.

Template logic:

- Bhutan has substantial forest biomass carbon, but it is unevenly distributed.
- Ecological gradients explain important variation.
- Reliability is strong in some strata and weaker in others.
- If included, climate-driven change is heterogeneous and uncertainty is spatially structured.

## 4.2 Ecological Interpretation

Interpret:

- why elevation matters
- why certain forest types are carbon-rich
- how productivity and climate interact
- what mountain system ecology explains about the observed structure

## 4.3 Comparison with Previous Studies

Compare with:

- global biomass products
- Himalayan studies
- regional carbon assessments
- mountain forest climate studies

Use comparison to show contribution, not just consistency.

## 4.4 Methodological Contribution

This subsection is important for novelty.

Explain:

- why spatial validation matters
- why reproducibility matters
- how this framework improves on less rigorous workflows
- what this paper contributes methodologically to mountain forest carbon assessment

## 4.5 Implications for Carbon Monitoring and Policy

Keep this grounded.

Discuss:

- MRV
- NDCs
- REDD+
- use of uncertainty in decision-making

Policy discussion should flow from the science, not replace it.

## 4.6 Limitations

Be explicit.

Potential limitations:

- field sample representativeness
- saturation or bias in high-biomass areas
- uncertainty in root-to-shoot conversion
- assumptions in carbon conversion
- future climate extrapolation risk
- incomplete ecosystem carbon pools if applicable

## 4.7 Future Research

Use this section to point to:

- SOC integration
- disturbance modeling
- longer-term climate sensitivity
- improved field validation
- mechanistic carbon models

## 5. Conclusion

Keep the conclusion tight.

The conclusion should:

- restate the main scientific contribution
- restate the wider significance
- state one disciplined take-home message

Template:

This study provides a reproducible and spatially validated framework for understanding Bhutan's forest biomass carbon across ecological gradients, strengthens the evidence base for mountain forest carbon assessment, and, where supported, identifies how future climatic change may alter these patterns with uneven certainty across the landscape.

## 11. Figure-by-Figure Blueprint

## Figure 1. Study area and ecological context

Purpose:

- orient the reader
- establish why Bhutan is environmentally heterogeneous

Should include:

- national location
- elevation
- major forest types

## Figure 2. National maps of AGB, BGB, and biomass carbon

Purpose:

- establish spatial baseline

## Figure 3. Carbon distribution across elevation bands

Purpose:

- show gradient structure clearly

## Figure 4. Carbon distribution across forest types

Purpose:

- show ecological stratification

## Figure 5. Validation plot(s)

Purpose:

- demonstrate reliability

## Figure 6. Residuals, error, or bias by stratum

Purpose:

- show where the model is weak

## Figure 7. NPP trends

Purpose:

- connect biomass patterns with productivity dynamics

## Figure 8. Environmental driver or climate sensitivity plots

Purpose:

- move from description to mechanism

## Figure 9. Future carbon change maps

Only if future analysis is mature.

## Figure 10. Uncertainty and climate novelty

Only if future analysis is mature.

## 12. Table-by-Table Blueprint

## Table 1. Data sources

Columns:

- dataset
- source
- year / period
- resolution
- role in analysis

## Table 2. National stock estimates

Columns:

- pool
- estimate
- uncertainty interval
- units

## Table 3. Carbon summaries by ecological strata

Columns:

- forest type
- elevation band
- area
- mean stock
- total stock
- uncertainty

## Table 4. Validation metrics

Columns:

- model
- validation design
- metric values
- overall
- by stratum

## Table 5. Scenario results

Only if future analysis is included.

## 13. Supplementary Material Blueprint

Put technical detail here, not in the core narrative.

Recommended supplementary items:

- extended data provenance table
- additional validation plots
- model comparison tables
- parameter sensitivity analysis
- extra scenario maps
- workflow reproducibility note

## 14. Analysis-to-Paper Dependency Matrix

Use this to decide whether a section can be drafted.

- Introduction depends on literature review and scope lock.
- Data section depends on finalized provenance table.
- Preprocessing section depends on corrected CRS and area logic.
- Biomass modeling section depends on finalized model selection.
- Validation section depends on spatial CV outputs.
- Results 3.1 and 3.2 depend on final historical maps and summaries.
- Results 3.3 depends on final validation package.
- Results 3.4 depends on NPP and driver outputs.
- Results 3.5 depends on future climate engine and uncertainty outputs.
- Discussion depends on all of the above.

If a dependency is missing, the section should not be finalized.

## 15. Drafting Workflow

Use this order:

1. Lock scope.
2. Freeze figures and tables.
3. Write Results from actual outputs.
4. Write Methods to match the real workflow exactly.
5. Write Introduction to support the evidence-based contribution.
6. Write Discussion around interpretation and limitations.
7. Write Abstract last.
8. Cut all claims that are stronger than the evidence.

## 16. Red-Team Writing Rules

- Never claim more than the model can defend.
- Never hide weak strata or high uncertainty.
- Never call correlation-squared "R2".
- Never present future maps without discussing uncertainty and novelty.
- Never use policy importance to distract from methodological weakness.
- Never leave reproducibility to supplementary materials only.

## 17. Final Instruction

This paper will become strong not when it sounds ambitious, but when every section is aligned with a real, defendable contribution.

The paper should leave a reviewer thinking:

- the scope is disciplined
- the methods are defensible
- the ecological interpretation is meaningful
- the validation is serious
- the uncertainty is honestly handled
- the conclusions are larger than Bhutan in relevance, but not larger than the evidence
