# Do public fund disclosures improve monthly sector allocation?

**Research note · Strata V3 · 28 December 2026**  
Study 1d1f391a8c632fa7. This is an AI-assisted historical experiment, with no claim of a new learning algorithm.

## Abstract

We test whether relative ranks learned from publicly reported sector ETF returns, flows, size and concentration improve a portfolio anchored to momentum and equal weighting. The test uses 319 accession-specific SEC reports, a release-time eligibility filter, and a separate transaction ledger. Across 33 evaluation months the policy earned 46.05% net versus 45.91% for momentum and 44.11% with the prediction switched off. The paired certainty-equivalent difference versus signal off was +50.34 annualized basis points with a 95% interval of [−15.56, +126.42]. The evidence is inconclusive.

## Motivation and question

Equal weighting is a serious alternative to estimated portfolios, as shown by [DeMiguel, Garlappi and Uppal (2009)](https://doi.org/10.1093/rfs/hhm075). [Gu, Kelly and Xiu (2020)](https://doi.org/10.1093/rfs/hhaa009) compare machine learning methods on much larger equity samples. [Gârleanu and Pedersen (2013)](https://doi.org/10.1111/jofi.12080) link forecast persistence and trading frictions. Our narrow question is whether a delayed filing signal improves a matched allocator after costs. [Ledoit and Wolf (2004)](https://doi.org/10.1016/S0047-259X(03)00096-4) motivate regularized covariance estimation.

## Materials and design

The original 11 Select Sector SPDR funds in the September 2019 public reporting cohort provide 87 monthly total returns per instrument through September 2026. The SEC's publication rules, field definitions and links are in [data.md](data.md). We require complete public releases, a one-full-day buffer, and historical training targets that cleared the same guard. Development used 2023. A fixed historical evaluation started in January 2024. Each period started with $100,000 independently.

V3 combines equal weighting and top-four momentum with a 20% active sleeve. Ridge regression learns one-month relative ranks. The optimizer trades off score, covariance risk and target turnover. The matched control zeroes the signal. The fee is five basis points per dollar traded. [Methods](methods.md) specifies the equations, feature definitions, V1 and V2 adaptations and controls. The evaluation uses monthly NAV marks. [Comparison.pdf](Comparison.pdf) gives the wealth figure and table.

## Findings

|Rule|2023 development|2024|2025|Jan–Sep 2026|2024–Sep 2026 cumulative|
|---|---:|---:|---:|---:|---:|
|V3|13.64%|21.42%|14.34%|5.19%|46.05%|
|V1 monthly|21.13%|16.45%|6.40%|12.94%|39.94%|
|V2 monthly|14.82%|21.51%|13.96%|4.19%|44.27%|
|Momentum|9.39%|27.23%|16.68%|−1.71%|45.91%|
|Equal weight|16.90%|16.26%|13.31%|8.58%|43.03%|

The evaluation carried holdings continuously between years. V3 trailed momentum in 2024 and 2025. Momentum's negative partial 2026 changed the cumulative ordering. The cost-free result favored momentum by about 0.10 percentage points. Turnover was 1.59 times capital annually for V3 and 2.77 for momentum. V3’s maximum monthly drawdown was 6.30% versus 7.96% for momentum.

Mean rank correlation for V3 was −0.019. V3 price only earned 45.94%. The extra fund features therefore contributed little to the observed return difference. At 25 basis points the same targets produced 44.78% for V3 and 43.70% for momentum. Sensitivity results are conditional on unchanged orders. They cannot predict actual execution quality. The primary test uses 5,000 overlapping three-month moving-block resamples with paired paths. One- and six-month block intervals also cross zero. Secondary comparisons are descriptive.

## Limits and replication

Eleven distinct joint quarterly reports underlie the 33 evaluation decisions. Shared constituents, a single issuer, current knowledge of past markets, filing errors, and implementation assumptions restrict generalization. This is a reproducible case study with an inconclusive result. Independent prospective validation across a larger investable universe would be required for a credible predictive claim.

Run `python lab.py full --fresh` in the installed environment. Inspect [the audit](audit.md), [protocol](../PROTOCOL.md) and [intervals](../results/intervals.csv). No external preregistration, brokerage execution or peer review occurred.
