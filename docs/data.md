# Point-in-time sources and transformations

### Record selection

The [SEC EDGAR submissions index](https://data.sec.gov/submissions/CIK0001064641.json) identifies the Select Sector SPDR Trust, CIK 0001064641. The frozen cohort is every fund series from the first quarter with public Form NPORT-P reports for the trust in this study, September 2019. Historical tickers in the interface label persistent SEC series and class IDs. See config/funds.json.

The acquisition on December 28, 2026 examined 374 NPORT-P XML documents covering 29 quarters through September 2026. Of those, 319 were matched by original series ID and class ID. The 55 excluded documents relate to later products. The eleven original funds were followed with no additions, substitutions, or gaps. A missing report causes a failure in a complete run. The source is one issuer and its original cohort does not represent all US funds.

Each row of [filings.csv](../data/filings.csv) contains a public accession, the SHA-256 of its XML, report month, filing date, acceptance timestamp, three reported returns, aggregate fund size, flows and concentration. Reconstruct the source link by removing the hyphens from the accession in the standard EDGAR path. For example [the XLE September 2023 record](https://www.sec.gov/Archives/edgar/data/1064641/000175272423267589/primary_doc.xml) has accession 0001752724-23-267589. Decision replay links to all eleven records used for its latest quarter.

### Why the dates are credible

- [Form N-PORT](https://www.sec.gov/files/formn-port.pdf), General Instruction F, specifies that third-month information becomes public upon filing. Use only public NPORT-P, rejecting confidential or mismatched XML. First and second month returns become available together with the third in the public report. Quarter-end dates are observation dates.
- The SEC [data dictionary](https://www.sec.gov/files/nport_readme.pdf) describes the first, second and third monthly returns under Item B.5. Values rtn1 through rtn3 go from earliest to latest month. Divide percent by 100 once. Fund returns already include distributions. Adding dividend cash again would double count it.
- Publication is guarded using the later of official filing day and acceptance day in New York, then midnight two calendar dates later. For example, a filing on February 27, 2024 becomes eligible at 00:00 ET on February 29. All funds must have cleared that guard. Quarters with staggered filings wait for the final eligible fund. Date-only metadata never permits same-day use.
- A 2026 retrieval of an accession-specific original report is different from downloading a revised full history. The release retains the original report identity and dates. It omits amendments, even if a correction becomes available later. The filing date and acceptance clock are evidence of public availability under SEC rules. They are not a measured data-vendor latency.
- No private monthly filings, current-vintage French series, market forecasts, FOMC pages, or later economic revisions enter the model. No model or scaler from the earlier projects is loaded.

### Fund fields

The flow ratio sums three monthly sales less redemptions and divides by ending net assets. It omits reinvestments. Size is the natural log of positive net assets in USD. Concentration is the sum of squared positive position fractions after dividing each positive reported pctVal by the total of those positive percentages. It is a summary of disclosed positions. Cash, short exposures and derivatives need separate interpretation.

### Source checks

The original source verification matched all 319 official records and SHA-256 digests. A separate check against State Street's per-fund historical NAV workbooks verified month order. Example [XLK issuer workbook](https://www.ssga.com/library-content/products/fund-data/etfs/us/navhist-us-en-xlk.xlsx). All 638 first and second months matched changes in per-share NAV within 0.005 percentage points, the reported rounding tolerance. All 319 quarter-end total net asset values agreed to a relative discrepancy below 1e-10. Raw NAV changes in quarter-end months can contain splits and distributions. Only the filed total returns were used. The later issuer workbooks were used exclusively for validation and are excluded.

### Recheck the filings

Training, backtesting and the dashboard run offline after installation. For a separate check against EDGAR, set `SEC_USER_AGENT` in your terminal with your name or organization and a contact email. Then run `python lab.py sources`. Follow the [SEC fair access guidelines](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data). Use your own contact details and keep them out of the repository.

The command uses the SEC submissions index and accession-specific XML. It compares the extracted records with the fixed snapshot, including each XML hash. Responses are cached under `.private/raw/` and reused on subsequent runs. The downloader runs serially and stops on HTTP 403 or 429. An unavailable document or an accession that has aged out of the recent submissions index can prevent an online recheck. No API key is required.
