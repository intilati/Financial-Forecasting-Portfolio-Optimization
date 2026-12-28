# January 2024 · one completed decision

Open Dashboard.html → Decision replay → Jan 2024. Look up XLE, the energy fund. All numbers below are from the first record of results/evaluation.json and the corresponding issuer link in the dashboard.

1. The common panel ends September 2023. The last filing date was November 28, 2023. The joint information set became usable November 30. [The XLE filing](https://www.sec.gov/Archives/edgar/data/1064641/000175272423267589/primary_doc.xml) is one of the eleven original records.
2. The model fit and decision occurred December 28, 2023 at 18:00 New York time. The one-month training panel had 36 eligible months, from October 2020 through September 2023. October, November and December 2023 remained unavailable.
3. XLE's reported net flow ratio was 0.046894. Positive position concentration was 0.108411. The 29 standardized features multiplied by the fitted coefficients, plus the intercept, gave 0.102341 as the raw relative rank prediction. In Decision replay choose XLE to see the largest contributions. Subtract the cross-sectional mean of clipped predictions and multiply by 0.006. The score was about 5.498 basis points of utility.
4. XLE was one of four momentum leaders. Its reference was 0.5 × 1/11 + 0.5 × 0.25 = 17.04545%. The optimizer chose a 17.02458% share within the active sleeve. V3 target = 0.8 × 17.04545% + 0.2 × 17.02458% = 17.04128%. A positive score does not force an overweight because risk and other assets also matter.
5. Simulated entry was December 29, 2023 at NAV. The initial fee left $100,000 / 1.0005 = $99,950.02. XLE received $17,032.76. The initial portfolio fee was $49.98.
6. The filed January total return for XLE was −0.50%. Across all funds, the account ended January at $100,398.67 before the next fee. That month’s outcome first became eligible in the joint data on May 30, 2024. No January performance was available to the February signal.

The ledger can value a simulated position retrospectively. The policy cannot read that valuation. This separation prevents an unreleased return from entering the optimizer through current portfolio weights.

![Decision replay, source accessions and targets](replay.png)
