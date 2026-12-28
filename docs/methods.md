# Methods, differences and implementation map

### Research design

Use July 2019 through September 2026 monthly total returns from the 11 original funds. A panel contains complete public filings from a single trust. Earliest signals begin in October 2020 after 12 disclosed observations. Refit the models every January holding period with a cutoff in December. The 2023 development simulation is separate from the January 2024–September 2026 evaluation. Each starts in cash with $100,000. Orders carry across year boundaries within a window. The results use an internal design lock and historical data. No live forward observation or external preregistration is claimed.

### Training and features

For a holding month m, fix the allocation on the penultimate NYSE session of m−1 at 18:00 ET. Simulate the trade at month-end NAV. For each training example construct the feature vector using its own earlier cutoff. For horizon h, compound each fund's monthly returns from m to m+h−1 and subtract the cross-sectional mean. Exclude a label until the joint filing covering its final month has cleared the release guard. Each split contains all 11 funds for a month. Longer horizons therefore have fewer training observations. Only the strictest eligible history feeds joint neural targets. No missing value substitution or random cross-validation is used.

Inputs in strata/book.py use the following definitions. Returns are decimal fractions. A rank r among N funds maps to 2(r−1)/(N−1)−1 with averaged ties. These calculations use only reports already visible at the decision.

|Features|Definition|
|---|---|
|last, two, quarter, half, year|Compound over the latest 1, 2, 3, 6 and 12 disclosed months.|
|mom|Twelve-month history excluding the latest reported month.|
|vol, down, draw|Six-month sample deviation, downside root mean square and current cumulative value relative to the six-month peak.|
|ma, strength_fraction|Cumulative value relative to its three-month average and fraction of absolute return contributed by positive months over three months.|
|beta, corr, excess|Twelve-month sensitivity and correlation against the equal-weight fund return, and three-month return minus peer mean.|
|mom_rank, vol_rank, last_rank, quarter_rank|Same-snapshot cross-sectional ranks.|
|stress, stress_mom, stress_beta|Three-month equal-weight volatility above the prior 75th percentile using up to 36 monthly estimates. Multiply this indicator by momentum and beta.|
|age, age_mom, age_last|Gap between entry month and most recent reported month, divided by six, and interactions with momentum and last return.|
|net_flow, log_size, concentration|Filing-only features defined in data.md.|
|fresh_flow, fresh_hhi|Divide flow and concentration by the filing age in months, with a floor of one.|

### Eight rules

1. **Equal weight** invests 1/11 in each sector.
2. **Momentum** allocates 25% to each of the four leaders by mom. Stable ticker order resolves ties.
3. **Blend** is the simple half-and-half reference b = (equal + momentum)/2.
4. **V1 monthly** fits a histogram gradient boosted regressor on the first 17 price-derived features for one-month relative return. It uses 100 iterations, depth 3, learning rate 0.05, minimum leaf 60, L2 penalty 1, no early stop, seed 42. Halve and center scores, then optimize absolute portfolio variance and turnover.
5. **V2 monthly** uses equal votes from ridge, XGBoost pairwise ranking, LightGBM, CatBoost, temporal convolution and gated temporal fusion over 1, 2, 3 and 6 months. Regressors learn within-month ranks. The last two encoders take 12 monthly observations of each fund's return, excess over the equal-weight market, rank and downside. The networks use three seeds (17, 42 and 73) and two epochs, with scaling fitted only to training sequences. Average seed predictions before ranking. For each fund divide its mean rank vote by one plus twice vote dispersion, center and multiply by 0.006. Use the constrained sleeve below.
6. **V3** fits standardized ridge regression on 29 channels with a fixed L2 penalty of 200 and one-month rank targets. With only 36 eligible training months at the first evaluation fit, the design restricts complexity. Clip predicted ranks to [−1,1], subtract the fund mean of those clipped predictions and multiply by 0.006. Each raw rank estimate is the intercept plus standardized inputs multiplied by their coefficients. The score is an optimizer input. It has no calibrated return interpretation.
7. **V3 price only** omits the final five fund disclosure features. It retains timing and regime features. This checks whether the extra filing information helps.
8. **Signal off** sets every active score to zero and retains the same optimizer and its own prior targets. This is the prespecified primary comparator.

### Portfolio optimization and performance

Let z be the AI sleeve and w = 0.8b + 0.2z the invested weights. Let C be monthly Ledoit–Wolf covariance over the last 24 available months or all released history if shorter. γ is 5 or 10 in the high-volatility regime. Let d denote the prior committed target, initially zero. Maximize

    aᵀz − (γ/2)(z − b)ᵀC(z − b) − 0.0005 ‖z − (d − 0.8b)/0.2‖₁
    sum(z) = 1, 0 ≤ zᵢ ≤ 0.25

A Clarabel quadratic program uses auxiliary variables for the absolute trades. V1 instead maximizes aᵀw − (γ/2)wᵀCw − 0.0005 ‖w−d‖₁ subject to the same long-only and cap constraints. A failed solve stops the study. Realized weights may drift between trades.

The optimizer never sees unreported mark-to-market weights. The scoring ledger alone uses realized drift. At entry, solve V = B − c Σ|Vwᵢ − hᵢ| by bisection with pre-trade wealth B and positions h. Buy or sell to Vw, then apply that holding month's total returns. Fees apply on both sides, including the initial purchase. Assume fractional units and no terminal liquidation. Wealth grows by the monthly net changes. Turnover is annualized two-sided traded value divided by pre-trade wealth. Annual growth uses 12 divided by the number of months. Sharpe uses the sample standard deviation and zero cash rate. Drawdown includes initial wealth and subsequent monthly marks.

The primary outcome is 12 × (mean monthly net return − 2.5 × sample variance), V3 less signal off. Aligned three-month moving blocks give 5,000 paired resamples (seed 351), with 1 and 6 months as sensitivities. Models remain fixed during resampling. The interval is approximate given only 33 observations and 11 distinct latest quarterly information sets. It does not measure uncertainty from trying multiple strategies.

### What happened to the original versions?

The old daily projects used French industry returns assumed to be available within 30 minutes of the close. The publication clock was unverified. Original archived net annual returns for the 2020–25 replay were 6.41% for V1 and 15.93% for V2. Their January 6–October 29, 2026 cumulative returns were 14.97% and 9.17%. Source is the previous StrataV2.zip, results/strategies.csv, runs replay-eb893b8383c3 and extension-de8084f0ce59. These old figures are historical context only.

The new monthly adaptations preserve the original model families and allocation ideas while changing the universe, horizons, training history, market clock and turnover proxy. V2 monthly omits daily macro and statement fields and the 49-industry panel. The V1 and V2 comparisons here measure how those ideas performed under the common SEC clock. They cannot show that V3 beat the original daily releases in live trading.
