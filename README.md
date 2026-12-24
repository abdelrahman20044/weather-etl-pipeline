# Weather ETL Pipeline

An incremental ETL pipeline for 10 Egyptian cities, built with Python and SQL Server. It extracts historical weather, loads only the dates it needs, preserves the source JSON, validates and transforms daily measurements, and loads them into a relational table for analysis.

The implementation uses small functions and a manual batch entry point.

Repository: [abdelrahman20044/weather-etl-pipeline](https://github.com/abdelrahman20044/weather-etl-pipeline).

## Data and scope

- Source: [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api).
- Cities: Cairo, Alexandria, Marsa Matruh, Port Said, Suez, Asyut, Luxor, Aswan, Hurghada, and Sharm El Sheikh. Codes, regions, and coordinates are in `CITIES` in `src/config.py`.
- Reanalysis model: `era5`.
- Time zone: `Africa/Cairo`.
- Period: from January 1, 2021 up to seven days before today.
- Measurements: daily maximum/minimum temperature in Celsius and total precipitation in millimeters.
- Table grain: one record per city per local weather date.

These are historical **reanalysis estimates**, not future forecasts or direct readings from a particular weather station. Returned grid coordinates can differ slightly from requested coordinates. Historical source values may be revised; preserved raw files and the fixed test fixture retain the responses used by this project.

## Architecture

```mermaid
flowchart LR
    C["City list and last loaded dates"] --> P["Choose dates per city"]
    P --> A["Open-Meteo API with retries"]
    A --> R["Save raw JSON"]
    R --> E["Validate and transform"]
    F["Saved JSON file"] -->|"--raw-file"| E
    E --> H["stg.daily_weather"]
    H --> K["Upsert procedure"]
    K --> I["dbo.daily_weather"]
    I --> Q["Quality check"]
    I --> J["Views"]
    K -.-> L["dbo.pipeline_run log"]
```

For each city, the pipeline looks up the last loaded date and requests only the days it needs. It saves the raw response before record validation. It then converts the parallel daily lists into dictionaries containing a Python `date` and numeric measurements. Each city is loaded into a staging table, then a stored procedure updates changed rows and inserts new ones in one transaction.

## Project structure

```text
.
├── README.md
├── requirements.txt
├── .gitignore
├── .env.example                 # Shareable connection configuration template
├── .env                         # Local configuration; excluded from Git
├── src/
│   ├── __init__.py
│   ├── config.py                # City list, date rules, API settings
│   ├── dates.py                 # Start and end dates for each city
│   ├── extract.py               # HTTP request, retries, JSON decoding
│   ├── raw_storage.py           # Exclusive file creation and text reading
│   ├── transform.py             # Record transformation and validation
│   ├── load.py                  # Staging load and upsert procedure call
│   └── pipeline.py              # Entry point, replay option, run logging
├── sql/
│   ├── schema.sql               # Database, final table, staging table
│   ├── upsert.sql               # Upsert stored procedure
│   ├── pipeline_run.sql         # Run log table and its procedures
│   ├── quality_check.sql        # Quality check procedure
│   ├── views.sql                # Monthly, ranking, and rolling-average views
│   └── analytics.sql            # January analytical queries
├── tests/
│   ├── fixtures/cairo_week.json # Fixed response for January 1–7, 2026
│   ├── test_dates.py            # Start-date and end-date rules
│   └── test_transform.py        # Transformation and validation
├── data/raw/                    # Runtime responses; excluded from Git
└── logs/pipeline.log            # Appended execution log; excluded from Git
```

The weekly fixture was copied once from an actual saved API response. It is committed with the tests, independently of runtime raw files. Do not regenerate it on every run.

## Requirements

- Windows and Python 3.12; developed and verified with Python 3.12.1.
- A running SQL Server instance and an account allowed to create the project database/table and read/write its data.
- The 64-bit [Microsoft ODBC Driver 17 for SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server), matching the configured driver name.
- SSMS or the SQL Server (`mssql`) extension in VS Code to execute setup and analysis scripts.
- Internet access for API runs; saved-file replay does not request the API but still needs SQL Server.

The current connection uses Windows Authentication. Python connects using the Windows identity of its process. No SQL password is required for this configuration.

## Setup

Run terminal commands from the project root, where `src/` and `requirements.txt` are located.

### 1. Create the Python environment

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If the environment's older bundled pip cannot validate your Windows certificate chain, an already up-to-date system pip can install into the target environment while using the system trust store:

```powershell
python -m pip --python .\.venv\Scripts\python.exe install -r requirements.txt
```

This alternative installs packages into `.venv`, not the system Python. Certificate verification remains enabled.

The commands below use the environment's interpreter explicitly, so activation is optional. In VS Code, select `.venv\Scripts\python.exe` through **Python: Select Interpreter**.

Dependencies are pinned in `requirements.txt`: `requests`, `pyodbc`, and `python-dotenv`. Standard-library modules such as `json`, `pathlib`, `logging`, and `unittest` do not require installation.

### 2. Create the database and table

Connect to your SQL Server in SSMS or the VS Code `mssql` extension, then execute these scripts in order: `sql/schema.sql`, `sql/upsert.sql`, `sql/pipeline_run.sql`, `sql/quality_check.sql`, and `sql/views.sql`.

`schema.sql` creates the `WeatherETL` database, `dbo.daily_weather`, and `stg.daily_weather`. `upsert.sql` creates the procedure `dbo.usp_upsert_daily_weather`. The other three create the run log, the quality check, and the analysis views. All scripts are safe to run again and keep existing data. If you set up an earlier version of this project, run all of them once.

Columns of `dbo.daily_weather` (the staging table has the same columns):

| Column | SQL type | Purpose |
|---|---|---|
| `city_code` | `VARCHAR(30) NOT NULL` | Stable city identifier |
| `weather_date` | `DATE NOT NULL` | Local weather date |
| `temperature_max_c` | `DECIMAL(5,2) NOT NULL` | Daily maximum temperature |
| `temperature_min_c` | `DECIMAL(5,2) NOT NULL` | Daily minimum temperature |
| `precipitation_mm` | `DECIMAL(8,2) NOT NULL` | Daily precipitation total |

The composite primary key is `(city_code, weather_date)`. CHECK constraints enforce nonnegative precipitation and minimum temperature not exceeding maximum temperature. Decimal columns store two fractional digits.

### 3. Configure the local connection

Copy the supplied template in the project root:

```powershell
Copy-Item .env.example .env
```

Edit `.env`, replacing `YOUR_SERVER` with the server/instance name used in your SQL client:

```dotenv
WEATHER_DB_CONNECTION="DRIVER={ODBC Driver 17 for SQL Server};SERVER=YOUR_SERVER;DATABASE=WeatherETL;Trusted_Connection=yes;"
```

`python-dotenv` loads this file on pipeline startup. An existing environment variable takes precedence over the file. A missing or blank setting stops execution. `.env` is excluded from Git; do not commit local connection credentials.

### 4. Review the cities and date rules

`src/config.py` holds the `CITIES` list and the date rules. To add a city, add one entry with a unique code; the next run loads its full history. Choose a city in a different ERA5 grid cell (about 0.25 degrees), otherwise it returns the same numbers as its neighbour.

## Run

### Fetch and load historical data

```powershell
.\.venv\Scripts\python.exe -m src.pipeline
```

For each city, the pipeline chooses the dates, saves the JSON response under `data/raw/`, validates/transforms it, and upserts the records.

| Situation | Start date | End date |
|---|---|---|
| City with no rows yet | 2021-01-01 | Today minus 7 days |
| City already loaded | Its last loaded date minus 7 days | Today minus 7 days |
| `--start-date` / `--end-date` given | Your value, for every city | Your value, for every city |

Load a specific period, for example to backfill older dates (a loaded city only moves forward by itself):

```powershell
.\.venv\Scripts\python.exe -m src.pipeline --start-date 2021-01-01 --end-date 2025-12-31
```

If one city fails, the error is logged, the other cities continue, and the exit code is `1`. Filenames contain the city, requested dates, and a UTC extraction timestamp with microseconds:

```text
cairo_2026-12-10_2026-12-17_20261224T161029128000Z.json
```

Raw storage uses exclusive creation mode `x`: an existing filename raises an error instead of being overwritten. Files contain the decoded response text written in UTF-8, not a packet-level HTTP capture.

### Replay a saved response

```powershell
.\.venv\Scripts\python.exe -m src.pipeline --raw-file "data/raw/YOUR_SAVED_RESPONSE.json"
```

Replace the example filename with an existing raw file. Replay reads and parses that file, makes no API request, and does not save another raw copy. Relative input paths are resolved from the current working directory.

The city and dates are read from the pipeline's own filenames. A file with any other name is treated as Cairo for January 1–31, 2026, so pass the dates it covers when they differ:

```powershell
.\.venv\Scripts\python.exe -m src.pipeline --raw-file tests/fixtures/cairo_week.json --end-date 2026-01-07
```

Replaying an old file writes its values over the stored ones, even if the source has revised those days since. To get the current values back, run the pipeline again with `--start-date` and `--end-date` for that period.

### Show command help

```powershell
.\.venv\Scripts\python.exe -m src.pipeline --help
```

Use module execution (`-m src.pipeline`) from the project root so imports such as `from src.extract import ...` resolve consistently.

## Validation and loading behavior

The transformation rejects:

- Invalid input types, empty city codes, and invalid or reversed date ranges.
- Missing or incorrect measurement units.
- Missing daily fields, non-list values, empty lists, and unequal lengths.
- Invalid, duplicate, or out-of-period dates and incomplete daily coverage.
- Missing, nonnumeric, boolean, NaN, or infinite measurements.
- Negative precipitation, temperatures outside the project's broad `[-100, 70]` Celsius limits, and minimum temperature exceeding maximum.

Zero precipitation is valid; it is not treated as missing. Transformation failure prevents the loading step from running. A raw file may already have been saved when validation fails.

For each city, the loader clears `stg.daily_weather`, fills it with the validated records, and calls `dbo.usp_upsert_daily_weather`. The procedure updates only rows whose values changed, inserts new city/date rows, and returns both counts. It uses `TRY/CATCH` and one transaction, so an error leaves the final table as it was before that city.

Repeated loading adds no duplicate rows. Because each run re-reads the last seven days, recent API revisions are picked up; use `--start-date` to refresh older dates. Run one pipeline process at a time, because all cities share the staging table.

After all cities finish, the pipeline runs `dbo.usp_check_daily_weather`. It fails, and the pipeline exits with code `1`, if it finds duplicate city/date rows, NULL values, a minimum above the maximum, or missing days. Every city must cover the full date range found in the table. A `--raw-file` replay does not run this check. To run it yourself:

```sql
EXEC dbo.usp_check_daily_weather;
```

## Logs and errors

Pipeline logs go to the terminal and append to `logs/pipeline.log`. They include each city's period, raw path, loading counters, and success or failure. Importing modules alone does not configure logging or start the pipeline.

Raw filename timestamps use UTC (`Z`). Logging timestamps use the execution machine's local time by default, so these displayed times can differ.

Lines from a real run on 2026-12-24, when all ten cities were already loaded:

```text
City started: city=cairo, last_loaded=2026-12-17, start=2026-12-10, end=2026-12-17
Summary: city=cairo, received=8, inserted=0, updated=0
Pipeline finished: succeeded=10, failed=0 []
```

Each city load is also recorded in `dbo.pipeline_run` with its dates, status, counts, and error message. The log is written outside the upsert transaction, so failure rows remain after a rollback. A row still marked `running` after the pipeline stops means the process was interrupted.

Runtime exceptions inside the pipeline execution boundary are logged with a traceback and exit code `1`; successful execution exits with `0`. HTTP requests use a timeout and `raise_for_status()`. Temporary API failures are retried up to 3 times (after 2, 4, and 8 seconds, or 60 seconds when rate limited). Other 4xx responses are not retried. Logs are local diagnostic files and may contain detailed server error messages; review them before sharing.

## Tests and verification

Run the automated tests without API or SQL Server access:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The 11 tests cover:

- **Dates:** a new city starts on 2021-01-01, a loaded city starts 7 days before its last date, `--start-date` and `--end-date` override the defaults, and a start after the end is rejected.
- **Transformation:** a valid week, a missing measurement, unequal list lengths, and a duplicate date.

These checks were run by hand against SQL Server and are not part of the automated tests:

- Running the pipeline twice in a row added no rows.
- A changed value updated one row; an invalid row rolled back the whole city.
- Failed loads stayed in `dbo.pipeline_run` after the rollback.
- The quality check caught duplicates, NULLs, a minimum above the maximum, and missing days.
- The setup steps worked from a new clone, a new Python environment, and an empty database on the same computer. Setup on a different computer has not been tested.

## SQL analysis

| View | Contents |
|---|---|
| `dbo.vw_monthly_weather` | Monthly averages and total precipitation per city; `days_count` shows incomplete months |
| `dbo.vw_monthly_city_ranking` | Cities ranked each month by average daily maximum; 1 is the hottest |
| `dbo.vw_rolling_7_day_average` | 7-day rolling averages per city; NULL for a city's first six days |

The results below are real, from 2026-12-24. Later source revisions can change them slightly.

### Rows loaded

```sql
SELECT COUNT(*) AS total_rows, COUNT(DISTINCT city_code) AS cities,
       MIN(weather_date) AS first_date, MAX(weather_date) AS last_date
FROM dbo.daily_weather;
```

| total_rows | cities | first_date | last_date |
|---|---|---|---|
| 21770 | 10 | 2021-01-01 | 2026-12-17 |

### Monthly averages

```sql
SELECT month_start, days_count, avg_max_c, avg_min_c, total_precipitation_mm
FROM dbo.vw_monthly_weather
WHERE city_code = 'cairo' AND month_start >= '2026-07-01'
ORDER BY month_start;
```

| month_start | days_count | avg_max_c | avg_min_c | total_precipitation_mm |
|---|---|---|---|---|
| 2026-07-01 | 31 | 36.51 | 23.80 | 0.00 |
| 2026-08-01 | 31 | 36.73 | 24.42 | 0.00 |
| 2026-09-01 | 30 | 34.20 | 22.74 | 0.00 |
| 2026-10-01 | 31 | 29.38 | 18.85 | 0.00 |
| 2026-11-01 | 30 | 26.53 | 15.50 | 0.30 |
| 2026-12-01 | 17 | 19.43 | 10.71 | 2.70 |

### Hottest cities in August 2026

```sql
SELECT heat_rank, city_code, avg_max_c
FROM dbo.vw_monthly_city_ranking
WHERE month_start = '2026-08-01'
ORDER BY heat_rank;
```

| heat_rank | city_code | avg_max_c |
|---|---|---|
| 1 | aswan | 41.78 |
| 2 | luxor | 40.15 |
| 3 | sharm_el_sheikh | 39.59 |
| 4 | asyut | 38.72 |
| 5 | suez | 37.13 |
| 6 | cairo | 36.73 |
| 7 | port_said | 35.49 |
| 8 | hurghada | 35.03 |
| 9 | alexandria | 32.19 |
| 10 | marsa_matruh | 31.31 |

### 7-day rolling average

```sql
SELECT TOP (5) weather_date, temperature_max_c, avg_max_7d_c, avg_min_7d_c
FROM dbo.vw_rolling_7_day_average
WHERE city_code = 'cairo'
ORDER BY weather_date DESC;
```

| weather_date | temperature_max_c | avg_max_7d_c | avg_min_7d_c |
|---|---|---|---|
| 2026-12-17 | 19.00 | 19.24 | 9.63 |
| 2026-12-16 | 15.90 | 19.36 | 9.74 |
| 2026-12-15 | 19.20 | 19.49 | 9.70 |
| 2026-12-14 | 19.00 | 19.20 | 9.51 |
| 2026-12-13 | 20.50 | 19.04 | 9.46 |

### Quality check

```sql
EXEC dbo.usp_check_daily_weather;
```

| check_name | problem_count | result |
|---|---|---|
| duplicates | 0 | pass |
| nulls | 0 | pass |
| min_above_max | 0 | pass |
| missing_days | 0 | pass |

### Cairo in January 2026

`sql/analytics.sql` contains:

1. Daily row count for Cairo during January 2026.
2. Hottest date(s) using `TOP (1) WITH TIES`.
3. Average daily maximum temperature and total precipitation.
4. Change in daily maximum temperature using `LAG()`.
5. An alternative hottest-date query using `DENSE_RANK()`.

The average is the average of **daily maxima**, not mean daily temperature. `LAG` computes the predecessor in ascending date order; the current query displays rows in descending date order. January 1 has a NULL difference because there is no preceding row within the filtered period. City/date filters are applied before ranking.

Results:

| Metric | Result |
|---|---|
| Days | 31 |
| Highest daily maximum | 27.70 °C |
| Hottest date | 2026-01-31 |
| Average daily maximum | 21.548387 °C |
| Total precipitation | 0.10 mm |

Loading these dates again updates any values the source has revised.

## Troubleshooting

| Symptom | Check |
|---|---|
| `ModuleNotFoundError: src` | Run from the project root using `python -m src.pipeline` with the environment's interpreter. |
| `WEATHER_DB_CONNECTION is required` | Confirm `.env` is in the project root and the setting is nonblank. |
| Driver not found | Confirm the installed ODBC driver name and architecture match the connection configuration. |
| Login/server connection failure | Check SQL Server is running, the server name matches your SQL client, and the process's Windows identity has access. |
| HTTP timeout or certificate failure | Check connectivity and certificate trust. The pipeline also trusts the Windows certificate store, which covers antivirus HTTPS scanning; do not disable certificate verification to bypass the problem. |
| `FileExistsError` during raw saving | The destination already exists; preserve it and use a new filename. |
| Replay rejects missing days | Pass `--start-date` and `--end-date` that match the saved file's coverage. |
| Missing file or malformed JSON | Verify the path and use a complete JSON response. |

## Learning and future work

Core learning topics include HTTP/JSON, paths, functions and modules, data contracts, automated tests, ODBC connectivity, parameterized SQL, transactions, idempotency, logging, and analytical SQL.

Potential extensions include extracting validation helpers after expanding tests, scheduling, and a persistent database integration-test suite. They are outside the current MVP.

Data attribution: weather data provided by [Open-Meteo](https://open-meteo.com/) using ERA5 reanalysis. Review the provider's [data sources and usage terms](https://open-meteo.com/en/docs/historical-weather-api) before redistributing or using the service beyond this learning project.
