# NYC Yellow Taxi Analytics Pipeline

[![Python 3.12+](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![dbt](https://img.shields.io/badge/Transform-dbt-FF694B?logo=dbt&logoColor=white)](https://www.getdbt.com/)
[![DuckDB](https://img.shields.io/badge/Warehouse-DuckDB-FFF000?logo=duckdb&logoColor=black)](https://duckdb.org/)
[![Streamlit](https://img.shields.io/badge/Dashboard-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)

A production-minded analytics engineering project that downloads public NYC Yellow Taxi trip data, transforms it into tested analytics models with dbt and DuckDB, and presents pipeline health and business metrics through email reports and a Streamlit dashboard.

The project is designed to be runnable locally and through GitHub Actions. Python's `taxiflow` CLI coordinates source downloads, dbt builds, execution audits, and notifications.

## Architecture

![Taxiflow pipeline architecture](img/architecture_v2.png)

The pipeline moves data through these stages:

1. **Ingest** monthly NYC TLC Yellow Taxi Parquet files and the taxi zone lookup.
2. **Stage** typed, cleaned, and deduplicated trip records in dbt.
3. **Enrich** trips with zone names, boroughs, payment labels, and trip metrics.
4. **Model** trip-level and daily-revenue marts in DuckDB.
5. **Validate and report** with dbt tests, an execution audit, and optional SMTP email.
6. **Explore** daily revenue and trip activity in Streamlit.

## What this project demonstrates

| Capability | Implementation |
| --- | --- |
| Pipeline orchestration | `taxiflow` CLI coordinates downloads, `dbt build`, audit reporting, email, and optional dashboard launch. |
| Analytics engineering | dbt source definitions, staging and intermediate models, marts, seeds, snapshots, macros, and tests. |
| Local analytics warehouse | DuckDB stores the development warehouse in `db/dev.duckdb`. |
| Incremental processing | `fct_trips` is incremental and keyed by `trip_id`; it adds trips later than the current maximum pickup timestamp. |
| Historical tracking | `taxi_zones_snapshot` uses dbt's check strategy to record changes to borough, zone, and service-zone attributes. |
| Data quality | Schema tests and singular SQL tests validate keys, relationships, accepted values, temporal ordering, and revenue reconciliation. |
| Operational visibility | The CLI and HTML email summarize dbt resource status, test results, execution time, and model row counts. |
| Dashboard | Streamlit displays trip, revenue, tip, and duration metrics with borough filters and Plotly charts. |
| Automation | GitHub Actions runs the pipeline on pushes to `main` and on manual dispatch, then publishes the production DuckDB file to a GitHub Release. |

## dbt project

The dbt lineage below shows the core path from source data to the daily revenue mart:

![Daily revenue dbt lineage](img/fct_daily_revenue_lineage.png)

### Models and grain

| Model | Layer | Materialization | Grain / purpose |
| --- | --- | --- | --- |
| `stg_yellow_trips` | Staging | Table | One row per generated trip ID; casts fields, filters invalid records, and deduplicates. |
| `stg_taxi_zones` | Staging | Table | One row per taxi zone with normalized borough information. |
| `int_trips_enriched` | Intermediate | View | Trip grain; adds pickup/dropoff zone details, payment labels, duration, and tip percentage. |
| `dim_zones` | Mart | Table | One row per zone, for descriptive location attributes. |
| `fct_trips` | Mart | Incremental table | One row per trip, keyed by `trip_id`, with trip measures and dbt load metadata. |
| `fct_daily_revenue` | Mart | Table | One row per pickup date, pickup borough, and payment type. |
| `taxi_zones_snapshot` | Snapshot | Snapshot | Historical versions of zone attributes for each `location_id`. |

### Data quality checks

The project includes dbt schema tests and singular SQL tests. Examples include:

- Unique and non-null trip and zone identifiers.
- Valid pickup and dropoff zone relationships.
- Accepted payment categories and non-negative revenue measures.
- Dropoff timestamps that do not precede pickup timestamps.
- Equal row counts between staged and enriched trips.
- Reconciliation of total trips and revenue between `fct_trips` and `fct_daily_revenue`.

Run `dbt build` to build the project resources and execute their associated tests.

## Docs

Structure, tests, and column descriptions were written along the way — the docs site is a rendering of work already done:

**→ [amitsharma.github.io/nyc_taxi_dbt_duckdb_docs/](https://itzmeamitsharma.github.io/nyc_taxi_dbt_duckdb_project/)**

The site shows:

- The full **lineage graph**
- **Model and column descriptions** from the YAMLs
- Which columns carry **tests**

## Dashboard

The Streamlit app reads the local DuckDB development warehouse and provides borough filters, key performance indicators, a daily revenue trend, and a trip-volume breakdown by payment type.

![NYC Yellow Taxi Streamlit dashboard](img/streamlit_dashboard.png)

## Pipeline email report

After a non-dry-run pipeline execution, `taxiflow` prints an audit summary and sends an HTML email unless `--no-email` is specified. The report includes model statuses and row counts along with data quality test results.

![Taxiflow pipeline email report](img/email_screenshot.png)

For local development, Docker Compose starts [Mailpit](https://mailpit.axllent.org/), which captures email without delivering it externally.

## Getting started

### Prerequisites

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)
- Internet access when downloading source data
- Docker Compose is optional and only needed for the local Mailpit email preview

### 1. Install dependencies

From the repository root:

```bash
uv sync
uv run dbt deps --project-dir analytics
```

### 2. Configure a local dbt profile

dbt requires a DuckDB profile named `analytics`. Create `~/.dbt/profiles.yml` (or another profile directory) with a path to the development database:

```yaml
analytics:
  target: dev
  outputs:
    dev:
      type: duckdb
      path: /absolute/path/to/nyc_taxi_dbt_duckdb_project/db/dev.duckdb
      threads: 4
```

Replace the example database path with the absolute path to this repository's `db/dev.duckdb`. Pass the profile directory to `taxiflow` using `--profile-dir` if it is not the dbt default directory. The checked-in [`ci/profiles.yml`](ci/profiles.yml) is configured for the CI `prod` target and writes to `db/prod.duckdb`; it is not the local dashboard profile.

### 3. Run the pipeline

To download data from January through April 2026 and build the project:

```bash
uv run taxiflow run --as-of 04-2026 --no-email --profile-dir ~/.dbt
```

`--as-of` accepts `MM-YYYY`, `DD-MM-YYYY`, or `YYYY`. If omitted, the CLI targets the current month. The downloader also refreshes the taxi zone lookup.

If you already have the required Parquet files in `data/raw/`, run without downloading:

```bash
uv run taxiflow run --static-run --no-email --profile-dir ~/.dbt
```

Add `--invoke-dashboard` to launch the Streamlit dashboard after the dbt build and pipeline report finish:

```bash
uv run taxiflow run --static-run --no-email --invoke-dashboard --profile-dir ~/.dbt
```

To rebuild incremental models from scratch:

```bash
uv run taxiflow run --static-run --full-refresh --no-email --profile-dir ~/.dbt
```

You can also invoke dbt directly after configuring the profile:

```bash
uv run dbt build --project-dir analytics
```

The resulting development warehouse is `db/dev.duckdb`. dbt artifacts, including the manifest and run results used by the audit report, are written under `analytics/target/`.

### 4. Manually launch the dashboard

After a successful build:

```bash
uv run streamlit run src/taxiflow/dashboard/app.py
```

The dashboard uses the local `db/dev.duckdb` warehouse.

### 5. Preview email locally (optional)

Start Mailpit:

```bash
docker compose up -d
```

Run the pipeline without `--no-email`, then open [http://localhost:8025](http://localhost:8025) to view the captured report. Stop Mailpit when finished:

```bash
docker compose down
```

For a non-local SMTP server, configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, and `ALERT_RECIPIENT` in the environment. Keep real credentials out of source control.

## GitHub Actions

The workflow in [`.github/workflows/taxiflow_pipeline.yml`](.github/workflows/taxiflow_pipeline.yml):

- Runs on pushes to `main` and manual dispatch.
- Installs the project with `uv`, downloads data through the requested date, and runs `taxiflow`.
- Uses the CI profile to build `db/prod.duckdb`.
- Uploads the production DuckDB file to the repository's `warehouse` GitHub Release.

Manual runs can select an `as_of` date and request a full refresh. The CI run disables email notifications.

## Configuration and operational notes

- Project defaults are in [`src/taxiflow/config/config.yml`](src/taxiflow/config/config.yml); supported environment overrides are listed above for SMTP and `DUCKDB_PATH`.
- Raw Parquet files and DuckDB database files are ignored by Git. They are downloaded or created locally and are not included in a fresh clone.
- A normal download run replaces matching existing Yellow Taxi Parquet files in `data/raw/` with the months from January through the requested `--as-of` period. Use `--static-run` to build from existing files without changing them.
- The incremental `fct_trips` model filters on the latest `pickup_at` already in the table. If source data is corrected or arrives late with an older pickup timestamp, use `--full-refresh` to recompute the model.
- The Streamlit dashboard currently expects the local development warehouse at `db/dev.duckdb`.

## Project layout

```text
.
├── .github/workflows/       # GitHub Actions pipeline
├── analytics/
│   ├── models/
│   │   ├── staging/         # Source cleanup and type casting
│   │   ├── intermediate/    # Trip enrichment
│   │   └── marts/           # Zone, trip, and daily revenue models
│   ├── snapshots/           # Zone history
│   ├── seeds/               # Taxi zone lookup
│   ├── macros/              # dbt macros
│   └── tests/               # Singular and generic tests
├── ci/                      # Production dbt profile for automation
├── data/raw/                # Downloaded monthly trip Parquet files
├── db/                      # Local and CI DuckDB warehouses
├── img/                     # README architecture and product screenshots
├── scripts/                 # Supporting data utilities
└── src/taxiflow/
    ├── dashboard/           # Streamlit app
    ├── config/              # YAML and environment configuration
    ├── dto/                 # Pipeline and audit data structures
    ├── auditor.py           # dbt results and model row-count audit
    ├── downloader.py        # NYC TLC source-data synchronization
    ├── notifier.py          # CLI and SMTP reports
    └── runner.py            # dbt build execution
```

## Data source

Trip records and the zone lookup are published by the [NYC Taxi and Limousine Commission](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page). The pipeline downloads monthly Yellow Taxi Parquet files and uses the taxi zone lookup CSV as a dbt seed.
