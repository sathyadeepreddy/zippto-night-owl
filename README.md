# Zippto Night Owl

**The midnight shift lost ₹631,513.43 in eight weeks.** A delivery earned ₹48.71 before the store charge. Each store averaged 32.75 orders a night. At the observed mix it needs 48 to cover ₹2,300. Gurugram and Hyderabad accounted for 83.81% of the loss.

Punnam Satyadeep Reddy · India AI Open · Data Analyst (Gen AI) · v1.1

**[Live dashboard](https://zippto-night-owl-axfyjate6limkmrc3cee7j.streamlit.app/)** · **[One-page CFO memo](https://github.com/sathyadeepreddy/zippto-night-owl/blob/main/reports/cfo_memo_1page.pdf)** · **[Full report](https://github.com/sathyadeepreddy/zippto-night-owl/blob/main/reports/zippto_night_owl_report.pdf)**

**Keep the ₹25 fee.** Waiving it raised night frequency by 14.85% but reduced eight-week variable contribution by ₹12.48 per assigned customer at night and ₹7.47 across all hours. A paid Bengaluru pilot is worth testing. The network still loses ₹214,831 over four weeks in the paid scenario. Bengaluru alone has a positive point estimate, +₹29,328, with a 95% range of −₹3,600 to +₹62,256.

[Fee experiment and daytime effects](docs/experiment.md) · [Demand forecast](docs/forecast.md) · [Statistical tables and intervals](docs/estimates.md)

[Answer table and SQL](docs/answers.md) · [Data dictionary](docs/data_dictionary.md) · [Audit](docs/audit.md) · [Cost ledger](docs/economics.md) · [Executed notebook](notebooks/zippto_night_owl_analysis.ipynb) · [AI judgment](docs/ai_judgment_log.md)

![Actual orders and break-even by city](reports/figures/04_breakeven.png)

| Launch period, 28 Sep – 22 Nov 2026 | Night | Day |
|---|---:|---:|
| Deliveries | 29,343 | 144,383 |
| Gross AOV | ₹475.08 | ₹575.30 |
| On time against promise | 80.31% | 66.58% |
| Contribution per order | −₹21.52 | ₹97.17 |
| Refund before applying 22% | −₹24.36 | ₹94.88 |
| Entire refund charged | −₹34.44 | ₹86.76 |

All hours use IST. Night is 00:00 inclusive to 04:00 exclusive. The delivery promise was 15 minutes at night and 10 during the day. Only 28.35% of night deliveries met the ten-minute standard.

## Run with the published data

Use Python 3.12 from the repository root. The DuckDB catalog reads its three companion Parquet files through repository-relative paths. Keep them together. The notebook runs without the raw inputs.

```bash
git clone https://github.com/sathyadeepreddy/zippto-night-owl.git
cd zippto-night-owl
python -m venv .venv
```

Activate with `.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` on macOS or Linux.

```bash
python -m pip install -r requirements.txt
python src/run_notebook.py
python src/build_reports.py
```

The PDF builder uses the published data, the answer table, the SQL source and fonts bundled with Matplotlib. It dates the memo in IST. Set the environment variable `REPORT_DATE=2026-12-21` to reproduce the published date. The 23 November to 20 December outlook is a forecast from the 22 November cutoff. No later actual orders were supplied.

## Verification

From the repository root with the Python 3.12 environment above, verify the public checkout without the original data:

```bash
python -m pytest tests/test_dashboard.py tests/test_reports.py -q
```

On 25 December 2026:

- Clean-repository dashboard and report tests above: **48/48 passed** (44 dashboard, four report).
- Additional non-raw checks in `tests/test_reconciliation.py`: **10/10 passed** (calendar and slices, calendar spine, documented queries, processed schema, panel join, arm and weekly metrics, halo and bridge, forecast origins and fit, forecast horizons, and interval and late windows).
- Raw-data tests: 32 remaining reconciliation cases were not run because the local v1.1 inputs below were unavailable. The earlier release passed 87 tests; the full current suite was not rerun today.

## Explore the dashboard

Run from the repository root with Python 3.12. The app needs no raw files, sign-in or API key.

```bash
python -m streamlit run app/dashboard.py
python -m pytest tests/test_dashboard.py -q
```

On Streamlit Community Cloud, use `sathyadeepreddy/zippto-night-owl`, branch `main`, entry point `app/dashboard.py`, and empty secrets. Cloud uses Python 3.14.11 and [app/requirements.txt](app/requirements.txt). The root requirements reproduce the analysis on Python 3.12.

- **Overview** opens on weeks 9–16 across all hours. Select Night 00–04 to see 29,343 orders, −₹21.52 per delivery and 80.31% on time. AOV uses gross GMV. Net GMV subtracts linked refunds. Repeat is the share of buyers placing at least two orders within the selection.
- **City & store economics** separates filtered contribution from demand per open night. Each order keeps the fraction of ₹2,300 calculated across the whole store-night. Empty shifts enter full-night, all-arm totals separately. The density comparison uses the selected cities and weeks with all four hours and both groups. Break-even uses the historical city mix or the indicated fee regime.
- **Experiment & halo** keeps the entire assigned population. Compare the eight-week result with the final four weeks and week 8. The three windows overlap.
- **4-week forecast** compares the current mix with a paid scenario. Both ranges describe modeled demand uncertainty. The paid Bengaluru estimate is positive but its 95% range crosses zero.
- **Audit & answers** keeps official question scopes fixed. Expand a question to run the published SQL and download its result. The cleaning view includes the original and corrected NIGHT15 hour distributions.
- **Ask the data** offers eight examples. Try “Night orders by weekday” or “Total night loss in Mumbai”. Ask for one grouping at a time. Delivery queries inherit the sidebar unless the prompt specifies a filter. Launch lift uses weeks 1–8 of the trial. Check the printed scope and SQL, especially for ambiguous phrasing.

The question interface selects predefined queries with validated filters. DuckDB opens read-only. A parser checks for one SELECT statement, including WITH queries. Answers return at most 100 rows with a five-second interrupt. CSV exports preserve the underlying values. The optional intent classifier stays off by default. If configured privately under `intent_adapter` with `enabled`, `url` (HTTPS chat completions endpoint), `model` and `api_key`, it requires an additional opt-in before sending an unmatched prompt. It may choose a known metric only. SQL always comes from the local templates.

## Rebuild from v1.1

Extract the organiser’s nine files directly into `data/raw/`. Keep their original names, including `questions.md`, which supplies the exact question text for the tests. The six CSV files are orders, customers, stores, riders, experiment_assignment and cost_rider_by_hour. Include cost_sheet.json. The input README is for reference.

```bash
python src/clean_and_build.py
python src/experiment_and_bonus.py
python src/render_tables.py
python -m pytest -q
python src/run_notebook.py
python src/build_reports.py
```

The reconciliation suite requires the original local inputs. They compare all 12 SQL answers with a separate Pandas calculation in integer paise. Counts and monetary totals are exact. Ratios and allocated margins are compared for equality at eight decimal places. Display tables round to two decimals except where extra precision matters.

## Repository map

| Path | Purpose |
|---|---|
| [src/clean_and_build.py](src/clean_and_build.py) | Validate inputs, run SQL and write the audit and results snapshot |
| [sql/01_clean.sql](sql/01_clean.sql) | Deduplicate events, attach refunds and freeze the store charge |
| [sql/02_answers_12.sql](sql/02_answers_12.sql) | Twelve standalone queries against the built catalog |
| [sql/03_unit_economics.sql](sql/03_unit_economics.sql) | Launch ledger across ten grains and fee-specific break-even estimates |
| [sql/04_experiment.sql](sql/04_experiment.sql) | Full assignment panel, including customer-weeks without orders |
| [sql/05_halo_and_backtest_checks.sql](sql/05_halo_and_backtest_checks.sql) | Independent day changes and city demand series |
| [src/experiment_and_bonus.py](src/experiment_and_bonus.py) | Customer estimates, 10,000 bootstrap draws, trend and subgroup tests |
| [src/forecast.py](src/forecast.py) | Rolling forecast comparison and margin scenarios |
| [src/render_tables.py](src/render_tables.py) | Rebuild the detailed statistical tables |
| [data/processed](data/processed) | DuckDB, Parquet and JSON. A project-specific buyer number joins trips and assignments. Original customer, order and rider IDs are omitted. |
| [tests/test_reconciliation.py](tests/test_reconciliation.py) | Independent calculations, clock cutoffs, refund links and cost conservation |
| [reports/figures](reports/figures) | Ten charts generated from the notebook |
| [src/build_reports.py](src/build_reports.py) | Build both PDFs with vector charts and an appendix drawn from the original SQL |
| [tests/test_reports.py](tests/test_reports.py) | Check answer text, scenario values, links and memo pagination |
| [app/dashboard.py](app/dashboard.py) | Navigation, filter state and scope badges |
| [app/ledger.py](app/ledger.py) · [app/assistant.py](app/assistant.py) | Cached aggregates, read-only SQL and supported questions |
| [tests/test_dashboard.py](tests/test_dashboard.py) | AppTest navigation, accounting, answer and query safety checks |

Direct SQL users can run 01 then 03 in a writable DuckDB database from the root and execute 02. The Python build adds schema checks and the JSON export. Use read-only connections for the published catalog.
