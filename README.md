# Zippto Night Owl

**The midnight shift lost ₹631,513.43 in eight weeks.** A delivery earned ₹48.71 before the store charge. Each store averaged 32.75 orders a night. At the observed mix it needs 48 to cover ₹2,300. Gurugram and Hyderabad accounted for 83.81% of the loss.

Punnam Satyadeep Reddy · India AI Open · Data Analyst (Gen AI) · v1.1

Phase 2 covers the fee experiment, daytime demand and four-week forecast. The dashboard is scheduled for Phase 3.

**Keep the ₹25 fee.** Waiving it raised night frequency by 14.85% but reduced eight-week variable contribution by ₹12.48 per assigned customer at night and ₹7.47 across all hours. A paid Bengaluru pilot is worth testing. The paid scenario still loses money across all four cities.

[Fee experiment and daytime effects](docs/experiment.md) · [Demand forecast](docs/forecast.md) · [Statistical tables and intervals](docs/estimates.md)

[Answer table and SQL](docs/answers.md) · [Audit](docs/audit.md) · [Cost ledger](docs/economics.md) · [Executed notebook](notebooks/zippto_night_owl_analysis.ipynb) · [AI judgment](docs/ai_judgment_log.md)

![Actual orders and break-even by city](reports/figures/04_breakeven.png)

| Launch period, 28 Sep – 22 Nov 2026 | Night | Day |
|---|---:|---:|
| Deliveries | 29,343 | 144,383 |
| Gross AOV | ₹475.08 | ₹575.30 |
| On time against promise | 80.31% | 66.58% |
| Contribution per order | −₹21.52 | ₹97.17 |
| Refund before applying 22% | −₹24.36 | ₹94.88 |
| Entire refund charged | −₹34.44 | ₹86.76 |

All hours use IST. Night is 00:00 inclusive to 04:00 exclusive. The delivery promise was 15 minutes at night and 10 during the day. A higher on-time share does not mean a faster trip.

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
```

## Rebuild from v1.1

Extract the organiser’s nine files directly into `data/raw/`. Keep their original names, including `questions.md`, which supplies the exact question text for the tests. The six CSV files are orders, customers, stores, riders, experiment_assignment and cost_rider_by_hour. Include cost_sheet.json. The input README is for reference.

```bash
python src/clean_and_build.py
python src/experiment_and_bonus.py
python src/render_tables.py
python -m pytest -q
python src/run_notebook.py
```

The tests require the original local inputs. They compare all 12 SQL answers with a separate Pandas calculation in integer paise. Counts and monetary totals are exact. Ratios and allocated margins are compared for equality at eight decimal places. Display tables round to two decimals except where extra precision matters.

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
| [app](app) | Reserved for the Phase 3 Streamlit entry point |

Direct SQL users can run 01 then 03 in a writable DuckDB database from the root and execute 02. The Python build adds schema checks and the JSON export. Use read-only connections for the published catalog.
