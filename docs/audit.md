# Leakage audit and limitations

**Conclusion.** The publication clock is based on identifiable public reports, with an extra eligibility buffer. The checks found no use of later filings in the tested signals or targets. This finding is specific to this release, these filings and the programmed calendar. There is no universal guarantee of zero leakage.

|Failure mode|Guard and evidence|
|---|---|
|Current-vintage returns inserted into the past|The model uses original SEC XML accessions. The release includes 319 factual records with acceptance, filing dates and hashes. See data.md.|
|Using the observation date as the publication date|All three months of a report enter together after a complete calendar day has passed. A late fund delays the whole quarter. test_single_late_series_holds_all delays XLK and removes three label months.|
|Training on unresolved returns|Every train date has its own dated feature history. Each target's last observation must be fully disclosed before the annual fit. test_period_end_time_and_embargo inspects 16 year-by-horizon combinations.|
|Random splitting or global scaling|Whole months enter in date order. Sklearn scalers and neural sequence transforms fit only on their eligible training windows. Tree fitting and all rank groups use eligible dates.|
|Future returns hidden inside turnover|The order function accepts only dated state, predictions and prior targets. Ex-post holdings and realized fees exist only in the scoring layer. The persisted order plan is written before scoring.|
|Future data affects current prediction|test_real_future_alteration_and_refit changes later and still-unreleased returns, flows, size and concentration. Earlier scores and targets must agree, and later inputs must change the fit outputs.|
|Using tomorrow's prices to enter today|Commit targets on the penultimate session. Execute at the next month-end NAV. Apply only the following month's total return. test_compounding_entry_fee_and_drift checks a two-fund account by hand.|
|Broken reporting or data cache|Frozen code and data hashes, result manifest and annual atomic NumPy forecast checkpoints. Tests inject damaged data and cache files. Hashes detect change and do not establish independent provenance.|

## A stronger reconstruction test

Run `python lab.py audit`. For every holding month, strata/audit.py physically removes all filing rows beyond the permitted date. A separate cut removes every record unavailable at the annual refit. The models are then fitted from scratch, with just one test date passed to the estimators. The replay reconstructs prior targets in order. A second ledger reconstructs holdings and cash from the saved transactions. Inspect [results/audit.json](../results/audit.json).

- 12 development and 33 evaluation dates passed. Across 8 strategies, 11 funds and 45 decisions, 3,960 target weights were checked.
- The largest target discrepancy was below 3.6 × 10⁻¹³ in absolute weight. Acceptance tolerance is 1e-7 for this replay. All forecast scores passed the 1e-8 absolute check. Every V2 monthly ensemble rank vote matched.
- Maximum reconstructed cash or wealth difference was below $0.000001. Independent execution checks do not validate the underlying reported returns.
- The replay changes the information available, not the strategy definition. It shares modeling code with the experiment. It cannot detect every common implementation or source mistake.

## Residual risks

There are only 11 distinct latest quarterly reports in the evaluation. An issuer can report errors. NPORT-P monthly returns are rounded. Fund NAVs can differ from actual market-price executions, and the simulation omits tax, bid–ask spreads, impact and intramonth drawdowns. The SEC clock models public availability, not a particular trader's observed latency. The issuer cross-check was for validation only. All test data are historical. V1 and V2 history was known during V3 design, so no claim of a perfectly blind or prospective test is justified.
