# Paper Structure and Storyline Blueprint

**Project:** Forest Carbon Modelling for Bhutan  
**Date:** 2026-04-11  
**Purpose:** Turn the project concept and review plans into a manuscript blueprint with a strong narrative, disciplined scope, and clear figure-table logic.

## 1. Strategic Recommendation

The paper should read as a **scientific contribution**, not as a technical project report and not as a policy note with maps. The central story should be:

**Bhutan is an unusually important and under-studied mountain forest carbon system, and this paper provides a reproducible, spatially validated, uncertainty-aware assessment of how forest carbon stocks are structured across elevation and forest types, how they relate to climate and productivity, and where future climate-driven change is likely to be robust or uncertain.**

That is the intellectual core. Everything in the manuscript should support that sentence.

## 2. Recommended Paper Identity

## Working Title Options

### Option A: Historical + Future Flagship Paper

**Climate sensitivity and future trajectories of Bhutan's forest carbon stocks across elevation gradients: a spatially validated, uncertainty-aware national assessment**

### Option B: Stronger, safer historical paper

**Spatially explicit estimation and validation of Bhutan's forest biomass carbon stocks across forest types and elevation gradients**

## Recommended Main Contribution Statement

This study delivers the first reproducible national-scale assessment of Bhutan's forest biomass carbon that is spatially validated, ecologically stratified, and explicitly designed to support both scientific interpretation and carbon-accounting relevance in a mountain forest system.

## 3. Decision Gate Before Writing

Choose the manuscript route before drafting.

### Route 1: Historical-only paper

Use this if:

- future projections are not fully implemented
- SOC is still incomplete
- uncertainty propagation is partial
- disturbance modeling is not mature

This route is the safest and most publishable in the near term.

### Route 2: Full flagship paper with future projections

Use this only if all of the following are ready:

- strong historical model
- spatial CV
- future climate engine
- uncertainty propagation
- extrapolation diagnostics
- disciplined claims

If even one of those pieces is weak, the paper will look over-scoped.

## 4. Preferred Storyline

The storyline should unfold in this order:

1. Bhutan matters scientifically and politically, but there is no rigorous, reproducible national-scale carbon assessment that fully resolves spatial ecological structure and uncertainty.
2. Mountain forest carbon in Bhutan is not uniform; it varies strongly by elevation, forest type, and environmental conditions.
3. Existing products and conventional workflows are not enough on their own because they often have weak local validation, poor treatment of spatial leakage, and limited uncertainty treatment.
4. This study builds a spatially explicit carbon workflow using remote sensing, inventory data, and ecological stratification to estimate and validate biomass carbon across Bhutan.
5. The results reveal not just carbon distribution, but the ecological patterning of carbon and the reliability limits of prediction.
6. If future modules are included: climate change will not affect all Bhutanese forests equally, and projection certainty is spatially uneven.
7. Therefore, the paper contributes both to mountain forest ecology and to policy-relevant carbon monitoring.

That storyline is strong because it goes from gap, to method, to ecological insight, to broader relevance.

## 5. Recommended Manuscript Structure

## Title

Use a title that signals:

- Bhutan
- forest carbon
- spatial rigor
- climate/elevation relevance

Avoid vague titles like "assessment of forest carbon under climate change using remote sensing and machine learning." That sounds generic.

## Abstract

Use a 6-part abstract:

1. **Context**
Bhutan is carbon-negative and forest-rich, but its forest carbon dynamics remain insufficiently characterized at national scale, especially across steep environmental gradients.

2. **Gap**
Previous work lacks a reproducible, spatially validated, uncertainty-aware national framework linking carbon stocks to ecological and climatic structure.

3. **Methods**
State the data sources, the modeling framework, the validation strategy, and the uncertainty approach in one compact paragraph.

4. **Main results**
Report 3-4 headline results only:
- national carbon estimate
- strongest ecological gradient
- model performance under spatial validation
- if included, major future projection finding

5. **Interpretation**
Explain what the results mean for mountain forest carbon science.

6. **Significance**
State why the paper matters beyond Bhutan.

## Introduction

The introduction should have **6 short subsections or 6 clear paragraph functions**.

### Paragraph 1: Global problem

Introduce forest carbon and why mountain systems matter.

### Paragraph 2: Why Bhutan is a scientifically valuable case

Emphasize:

- carbon-negative national context
- steep topographic and climatic gradients
- diverse forest types
- MRV and climate-policy relevance

### Paragraph 3: What the literature already does

Briefly summarize:

- global biomass products
- regional Himalayan forest carbon studies
- climate-sensitive carbon modeling studies

### Paragraph 4: What the literature is missing

This is the critical paragraph.

State that the missing elements are:

- national-scale reproducibility
- local validation
- spatially independent validation
- uncertainty-aware carbon accounting
- ecological interpretation across elevation and forest types

### Paragraph 5: What this study does

State your framework precisely.

### Paragraph 6: Contributions and research questions

End the introduction with:

- 3-4 concrete contributions
- the exact research questions

## Methods

The methods must be written in the same order that supports the results.

### 2.1 Study area

Include:

- location
- elevation range
- forest cover context
- ecological zonation relevance

### 2.2 Data sources

Organize into:

- field inventory data
- biomass products
- spectral/topographic predictors
- productivity data
- climate data
- disturbance data

For each, state:

- source
- spatial resolution
- temporal coverage
- role in analysis

### 2.3 Data preprocessing

Include:

- CRS and analysis grid
- alignment and resampling rules
- masking rules
- handling of nodata
- stratification framework

This section must make it impossible for a reviewer to question whether the geospatial pipeline is coherent.

### 2.4 Biomass estimation framework

This is the scientific core.

Explain:

- response variables
- predictor variables
- candidate models
- model selection logic
- ensemble logic if used

Avoid writing this as if the final model was obvious from the start.

### 2.5 Belowground and carbon conversion

Explain:

- root-to-shoot logic
- carbon fraction assumptions
- CO2 conversion
- whether these are deterministic or uncertainty-aware

### 2.6 Validation design

This must be a stand-alone section.

Include:

- spatial block CV
- strata
- evaluation metrics
- bias assessment
- independent or secondary validation if available

This section is one of the most important in the paper.

### 2.7 Uncertainty assessment

Describe:

- predictive uncertainty
- conversion uncertainty
- scenario uncertainty if future projections are included
- interval construction

### 2.8 Future projection framework

Only include if fully implemented.

Explain:

- climate inputs
- historical-to-future transfer logic
- sensitivity variables
- novelty diagnostics
- disturbance treatment

### 2.9 Statistical analysis and summaries

State how you summarized by:

- forest type
- elevation band
- district
- protected status if used

## Results

The results section should not follow the code modules. It should follow the scientific argument.

### 3.1 National baseline and spatial patterning

Show:

- national stock estimates
- broad spatial maps
- first major ecological contrasts

Use:

- Figure 1: study area and ecological context
- Figure 2: national AGB/BGB/carbon maps
- Table 1: national totals and uncertainty

### 3.2 Carbon variation across forest types and elevation bands

This section gives ecological depth.

Show:

- carbon by forest type
- carbon by elevation band
- interaction of type and elevation if strong

Use:

- Figure 3: elevation-carbon profiles
- Figure 4: forest type comparison
- Table 2: stratified summaries

### 3.3 Model performance and reliability

This section is essential and should not be buried.

Show:

- spatial CV performance
- bias
- residual structure
- which strata are strong or weak

Use:

- Figure 5: observed vs predicted
- Figure 6: residuals or error by stratum
- Table 3: validation metrics

### 3.4 Productivity and climate sensitivity

Use this section to move from description to explanation.

Show:

- NPP trends
- relationship to biomass patterns
- climate sensitivity or environmental effects

Use:

- Figure 7: NPP trend map
- Figure 8: partial effects / driver importance / sensitivity plots

### 3.5 Future trajectories and uncertainty

Only if full future analysis is mature.

Show:

- projected change under SSPs
- uncertainty by region
- areas of novel climate space

Use:

- Figure 9: future carbon change maps
- Figure 10: uncertainty and climate novelty
- Table 4: scenario summaries

## Discussion

The discussion should have **five moves**.

### 4.1 Main finding

Restate the strongest scientific result in one paragraph.

### 4.2 Ecological interpretation

Explain:

- why carbon varies with elevation
- why certain forest types dominate stocks
- why productivity and climate sensitivity differ

### 4.3 Comparison with previous literature

Compare with:

- global biomass products
- Himalayan forest studies
- mountain carbon or climate sensitivity studies

### 4.4 Implications for monitoring and policy

Only after scientific interpretation.

Discuss:

- MRV relevance
- NDC/REDD+ value
- where uncertainty matters for policy use

### 4.5 Limitations and future work

Be precise.

State:

- what is estimated directly
- what is inferred
- where uncertainty is high
- what assumptions are strongest
- what should be improved next

Honest limitations increase reviewer trust.

## Conclusion

The conclusion should do three things:

- restate the scientific contribution
- restate the broader relevance
- identify the next research frontier without exaggeration

Do not use the conclusion to introduce new claims.

## 6. Figure and Table Logic

## Core Figure Set

### Historical paper

- Figure 1: Bhutan study area, elevation, and forest-type context
- Figure 2: national AGB/BGB/carbon stock maps
- Figure 3: carbon distribution by elevation band
- Figure 4: carbon distribution by forest type
- Figure 5: validation scatterplots and performance summary
- Figure 6: residual or error stratification plots
- Figure 7: NPP trend map and national trend summary
- Figure 8: ecological driver or sensitivity plots

### Full flagship paper

Add:

- Figure 9: future carbon change under SSP scenarios
- Figure 10: uncertainty width and climate novelty maps

## Core Table Set

- Table 1: data sources and roles
- Table 2: national totals and uncertainty
- Table 3: validation metrics overall and by stratum
- Table 4: forest type and elevation summaries
- Table 5: scenario summaries if future analysis is included

## 7. Writing Rules

- The paper must tell one story, not many.
- Do not organize the manuscript by software modules.
- Do not present maps without interpretation.
- Do not present validation as an appendix-level detail.
- Do not oversell the future projections if uncertainty is high.
- Do not claim "ecosystem carbon" if only biomass carbon is fully implemented.
- Do not write policy significance before scientific significance is established.

## 8. Claim Discipline

Use these formulations carefully.

### Safe claims

- "spatially explicit"
- "national-scale"
- "spatially validated"
- "uncertainty-aware" if uncertainty is truly quantified
- "ecologically stratified"

### Dangerous claims

- "comprehensive ecosystem carbon" unless SOC, litter, and deadwood are complete
- "robust future projections" unless extrapolation and uncertainty are handled properly
- "high accuracy" unless spatial CV genuinely supports it
- "first" unless confirmed carefully against literature

## 9. Analysis-to-Manuscript Mapping

Every major analysis product should already have a manuscript destination.

- National raster outputs -> Results 3.1
- Forest type and elevation summaries -> Results 3.2
- Spatial CV outputs -> Results 3.3
- NPP and climate sensitivity outputs -> Results 3.4
- Future scenario outputs -> Results 3.5
- Uncertainty outputs -> Results 3.3 and 3.5

If an analysis has no manuscript role, it is probably not essential.

## 10. Recommended Writing Workflow

1. Freeze the scope.
2. Freeze the final analysis outputs.
3. Build all figure captions before drafting the full paper.
4. Write Results first from actual outputs.
5. Write Methods to match Results exactly.
6. Write Introduction to support the actual contribution, not the original ambition.
7. Write Discussion last.
8. Cut anything that is impressive technically but weak narratively.

## 11. Final Recommendation

The strongest version of the paper is not the broadest one. It is the version where:

- the contribution is sharp
- the validation is hard to attack
- the ecological interpretation is strong
- the uncertainty is visible
- the manuscript claims never exceed the evidence

If you maintain that discipline, the paper will read like a serious scholarly contribution rather than a large but fragile technical exercise.
