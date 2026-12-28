# Strata V3 | Point-in-time ETF forecasting and portfolio optimization

**Can a forecast based on delayed public filings improve a simple sector portfolio?** Strata reconstructs what an investor could have known before each monthly decision, ranks 11 US sector ETFs and compares eight allocation rules after trading costs.

The model-assisted portfolio returned **46.05% cumulatively** over 33 months, compared with **45.91% for momentum**. Removing trading costs reversed their order. A separate test against the same optimizer with forecasts switched off found no conclusive evidence of added value.

[Research brief (PDF)](docs/Comparison.pdf) · [Methods](docs/methods.md) · [Publication audit](docs/audit.md) · [Results (CSV)](results/performance.csv)

![Strata dashboard comparing monthly account values, drawdowns and strategy returns](docs/dashboard.png)

## Explore the study

Download the repository ZIP, extract it and open [Dashboard.html](Dashboard.html) locally. GitHub displays the file as source. The standalone dashboard includes Plotly and the saved results, so it works offline without Python, a server or API credentials.

- **Decision replay** shows which filings informed a trade, how each model input contributed and what happened afterward. Start with [XLE in January 2024](docs/walkthrough.md).
- **Publication audit** compares eligibility, decision and execution dates with the date each outcome became available for training.
- **Robustness** holds target weights fixed and varies costs from 0 to 25 basis points per dollar traded.

## Historical evaluation

Each strategy starts with $100,000 in January 2024 and carries its positions through September 2026. The simulation charges 5 basis points (0.05%) on purchases and sales, including the initial investment. The separate 2023 development run is excluded.

| Strategy | Cumulative net return | Annualized growth | Max drawdown¹ | Ending value |
|:--|--:|--:|--:|--:|
| **Strata V3** | **46.05%** | **14.77%** | **−6.30%** | **$146,047.84** |
| Momentum | 45.91% | 14.73% | −7.96% | $145,906.91 |
| Equal weight | 43.03% | 13.90% | −6.52% | $143,032.11 |
| V1 monthly | 39.94% | 13.00% | −11.87% | $139,939.18 |
| V2 monthly | 44.27% | 14.26% | −6.61% | $144,271.74 |
| 50/50 blend | 44.71% | 14.38% | −5.86% | $144,707.57 |
| Signal off | 44.11% | 14.21% | −6.07% | $144,111.92 |
| V3 price only | 45.94% | 14.74% | −6.29% | $145,938.94 |

¹ Drawdowns use month-end values. V1 and V2 are monthly adaptations retrained on the same filings. The [research note](docs/manuscript.md) separates calendar years and describes the comparisons.

**Costs changed the ranking.** With no trading fees, momentum returned 46.46% and V3 returned 46.37%. V3 traded less. At the assumed cost it finished $140.93 ahead per $100,000 invested. See [fee scenarios](results/costs.csv).

**How much did the forecast help?** The primary comparison switches off the forecast while retaining the allocation rules and optimizer. The estimated improvement in annualized risk-adjusted utility was +50.34 basis points. The [paired 95% bootstrap interval](results/intervals.csv) ranged from −15.56 to +126.42 basis points and included zero. V3's mean monthly rank correlation was −0.019.

## How a decision works

| Stage | Implementation | Output |
|:--|:--|:--|
| Reconstruct history | [SEC extraction](strata/sec.py) and [publication timing](strata/book.py) | 319 original NPORT-P filing records across 29 quarters. A quarter enters only after all 11 filings pass the release buffer. |
| Train and forecast | [Annual walk-forward fits](strata/learn.py) | A standardized Ridge model uses 29 features to estimate next-month relative ranks. Each fit uses only outcomes already public at its cutoff. |
| Allocate | [Portfolio solver](strata/portfolio.py) | 40% equal weight, 40% top-four momentum and 20% allocated by a constrained Clarabel optimizer using scores, covariance and turnover. |
| Simulate | [Experiment runner](strata/study.py) | Targets are saved before a separate ledger applies realized returns, position drift and fees. |
| Validate | [Truncated-data replay](strata/audit.py) | Refit each decision using only filings eligible at each cutoff and independently reconstruct cash balances. |

The [V2 monthly comparator](strata/temporal.py) includes PyTorch temporal convolutions and a gated LSTM with attention alongside Ridge and tree models. V3 uses Ridge for its forecast. All models use the [same fund universe](config/funds.json).

For January 2024, the newest eligible returns were from September 2023. The decision was fixed on December 28, modeled execution occurred December 29, and the January outcome became eligible on May 30, 2024. The [decision calendar](results/calendar.csv) records every cutoff.

## Reproduce locally

Use **64-bit Python 3.12** on Windows x64 or Linux x86-64. Run commands in the directory containing `lab.py`. The initial installation downloads CPU packages, including PyTorch. The launcher uses the local `.venv` automatically.

**Windows PowerShell**

```powershell
py -3.12 setup_env.py
py -3.12 lab.py check
py -3.12 lab.py predict 2024-01
py -3.12 lab.py dashboard
```

**Linux**

```bash
python3.12 setup_env.py
python3.12 lab.py check
python3.12 lab.py predict 2024-01
python3.12 lab.py dashboard
```

Open <http://127.0.0.1:8513/> for the read-only dashboard. Stop the server with Ctrl+C or run other commands in a second terminal. The January replay should put XLE first at approximately `+0.10234`. This is a relative rank estimate.

### Train and audit

Use the same Python launcher as above in place of `python` if necessary.

| Command | Purpose |
|:--|:--|
| `python lab.py verify` | Check the frozen study inputs and saved evidence against their digests. |
| `python lab.py train --fresh` | Refit all models and compare allocations and performance with the saved study. |
| `python lab.py audit` | Rebuild 45 decisions, including development, and compare 3,960 target weights across the eight strategies. |
| `python lab.py report` | Rebuild the offline dashboard and PDF from the published results. |
| `python lab.py full --fresh` | Run verification, lint, tests, fresh training, audit and report generation. |

Fresh runs write to `runs/` and leave the published [results](results/) intact. Use `train` without `--fresh` to reuse validated annual checkpoints. For a separate online check of the source XML, follow the [EDGAR instructions](docs/data.md). The [CI workflow](.github/workflows/verify.yml) runs the evidence, lint and test checks on Linux.

The optional [browser smoke test](tests/browser.py) uses Playwright and Chromium in a separate test environment. Run `python tests/browser.py` from the project root with both available.

## Interpretation and reproducibility

The 33 evaluation months span only 11 distinct quarterly information sets from one issuer. Results assume fractional shares at month-end net asset value and omit taxes, market impact, bid–ask spreads and intramonth losses. No live orders were placed. The [study protocol](PROTOCOL.md) is an internal design record for a historical experiment.

The [frozen inputs](config/frozen.json) and [results manifest](results/manifest.json) identify study `1d1f391a8c632fa7`. Editing a locked file, including line endings, can invalidate verification. Keep the release intact when reproducing it. The dashboard bundles Plotly.js under its [MIT notice](docs/plotly-license.txt).
